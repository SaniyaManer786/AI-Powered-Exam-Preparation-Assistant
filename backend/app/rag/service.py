from __future__ import annotations

import gc
import hashlib
import json
import shutil
import threading
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .config import (
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    EMBEDDING_DIMENSION,
    EMBEDDING_MODEL_NAME,
    SubjectScope,
    ensure_scope_dirs,
    relative_to_root,
)
from .chunker import chunk_text, chunk_id, dedupe_key
from .embeddings import embed_query as default_embed_query, embed_texts
from .loader import inspect_pdf_source, read_markdown_file
from .ranking import candidate_count, rerank_results
from .vector_store import build_faiss_index, load_index, save_index, search

_index_cache: dict[tuple[str, str], tuple[tuple, object, list]] = {}
_index_cache_lock = threading.Lock()


def _load_index_cached(index_path: Path, meta_path: Path):
    """Load a FAISS index + metadata once and reuse it until the files change."""
    try:
        index_stat = index_path.stat()
        meta_stat = meta_path.stat()
    except OSError:
        return None, None
    key = (str(index_path), str(meta_path))
    stamp = (
        index_stat.st_mtime_ns,
        index_stat.st_size,
        meta_stat.st_mtime_ns,
        meta_stat.st_size,
    )
    with _index_cache_lock:
        cached = _index_cache.get(key)
        if cached is not None and cached[0] == stamp:
            return cached[1], cached[2]
    index, metadata = load_index(index_path, meta_path)
    if index is not None:
        with _index_cache_lock:
            _index_cache[key] = (stamp, index, metadata)
    return index, metadata


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _identify_pdf(path: Path, inspection: dict) -> dict:
    metadata = inspection.get("metadata") or {}
    title = str(metadata.get("title") or "").strip()
    author = str(metadata.get("author") or "").strip()
    sample = "\n".join(
        page["text"] for page in inspection.get("pages", [])[:10] if page.get("text")
    )[:6000]
    cover_sample = "\n".join(
        page["text"][:600] for page in inspection.get("pages", [])[:2] if page.get("text")
    )
    known = [
        (
            "Dive into Deep Learning",
            "Dive into Deep Learning",
            "Aston Zhang, Zachary C. Lipton, Mu Li, Alexander J. Smola",
        ),
        (
            "goodfellow",
            "Deep Learning",
            "Ian Goodfellow, Yoshua Bengio, Aaron Courville",
        ),
        (
            "Pattern Recognition and Machine Learning",
            "Pattern Recognition and Machine Learning",
            "Christopher M. Bishop",
        ),
        (
            "reinforcement learning: an introduction",
            "Reinforcement Learning: An Introduction",
            "Richard S. Sutton, Andrew G. Barto",
        ),
    ]
    if title:
        return {"title": title, "author": author, "identity_status": "identified", "reason": "PDF metadata"}
    if "pragationline" in cover_sample.lower() and "deep learning" in sample.lower():
        return {
            "title": "Deep Learning (Nirali, AI & Data Science, Sem VIII)",
            "author": "Dr. Snehal R. Rathi, Amruta V. Patil, Girish J. Navale, Neha S. Patil",
            "identity_status": "identified",
            "reason": "cover and syllabus OCR",
        }
    for needle, known_title, known_author in known:
        if needle.lower() in cover_sample.lower():
            return {
                "title": known_title,
                "author": author or known_author,
                "identity_status": "identified",
                "reason": "cover text",
            }
    if sample:
        first_line = next((line.strip() for line in sample.splitlines() if line.strip()), path.stem)
        return {
            "title": first_line[:180],
            "author": author,
            "identity_status": "tentative",
            "reason": "first extractable text",
        }
    return {
        "title": path.stem,
        "author": author,
        "identity_status": "unresolved",
        "reason": "No extractable cover text; OCR is required to confirm identity.",
    }


def _manifest(scope: SubjectScope, summary: dict) -> dict:
    return {
        "scope": scope.as_dict(),
        "embedding_model": EMBEDDING_MODEL_NAME,
        "embedding_dimension": EMBEDDING_DIMENSION,
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
        "faiss_index": "IndexFlatL2",
        "image_retrieval": "text_chunks_with_image_asset_metadata",
        "visual_understanding": False,
        "created_at": _utcnow(),
        **summary,
    }


def _backup_existing(scope: SubjectScope) -> None:
    stamp = datetime.now().strftime("%Y%m%d%H%M%S%f")
    for path in (scope.index_path, scope.meta_path, scope.manifest_path):
        if path.exists():
            shutil.copy2(path, path.with_name(f"{path.name}.{stamp}.bak"))


def _markdown_source_record(path: Path, source_type: str, info: dict, body: str, status: str, chunks: int) -> dict:
    return {
        "source_type": source_type,
        "source_filename": path.name,
        "source_path": relative_to_root(path),
        "sha256": _file_sha256(path),
        "bytes": path.stat().st_size,
        "title": info.get("title", path.stem),
        "source_url": info.get("source_url", ""),
        "content_chars": len(body),
        "chunks": chunks,
        "status": status,
    }


def _collect_markdown_dir(
    directory: Path,
    source_type: str,
    scope: SubjectScope,
    metadata: list[dict],
    seen_content: set[str],
    source_records: list[dict],
    errors: list[str],
) -> tuple[int, int, int]:
    files = sorted(directory.rglob("*.md")) if directory.exists() else []
    indexed = 0
    skipped = 0
    for path in files:
        try:
            text, info = read_markdown_file(path)
            content_key = dedupe_key(text)
            if not text or content_key in seen_content:
                status = "empty" if not text else "duplicate_skipped"
                source_records.append(_markdown_source_record(path, source_type, info, text, status, 0))
                skipped += 1
                continue
            seen_content.add(content_key)
            chunks = chunk_text(text)
            if not chunks:
                source_records.append(_markdown_source_record(path, source_type, info, text, "empty", 0))
                continue
            for i, chunk in enumerate(chunks, start=1):
                metadata.append({
                    "chunk_id": chunk_id(scope.as_dict(), source_type, relative_to_root(path), None, i),
                    **scope.as_dict(),
                    "source_type": source_type,
                    "source_filename": path.name,
                    "source_path": relative_to_root(path),
                    "source_url": info.get("source_url", ""),
                    "page_number": None,
                    "topic": info.get("title", path.stem),
                    "chunk_text": chunk,
                    "image_assets": [],
                })
            indexed += 1
            source_records.append(_markdown_source_record(path, source_type, info, text, "indexed", len(chunks)))
        except Exception as exc:
            errors.append(f"{path.name}: {exc}")
            source_records.append({
                "source_type": source_type,
                "source_filename": path.name,
                "source_path": relative_to_root(path),
                "status": "failed",
                "errors": [str(exc)],
            })
    return len(files), indexed, skipped


def collect_chunks(
    scope: SubjectScope,
    website_dir: Path | None = None,
    books_dir: Path | None = None,
    web_resources_dir: Path | None = None,
    assets_dir: Path | None = None,
    ocr_mode: str = "auto",
) -> tuple[list[dict], dict]:
    website_dir = website_dir or scope.website_dir
    web_resources_dir = web_resources_dir or scope.web_resources_dir
    books_dir = books_dir or scope.books_dir
    assets_dir = assets_dir if assets_dir is not None else scope.assets_dir
    if ocr_mode not in ("auto", "never", "always"):
        raise ValueError("ocr_mode must be auto, never, or always")
    metadata: list[dict] = []
    source_records: list[dict] = []
    errors: list[str] = []
    seen_content: set[str] = set()
    documents = 0
    skipped_duplicates = 0

    website_files, website_indexed, website_skipped = _collect_markdown_dir(
        website_dir, "website", scope, metadata, seen_content, source_records, errors
    )
    documents += website_indexed
    skipped_duplicates += website_skipped

    web_files, web_indexed, web_skipped = _collect_markdown_dir(
        web_resources_dir, "web_resource", scope, metadata, seen_content, source_records, errors
    )
    documents += web_indexed
    skipped_duplicates += web_skipped

    pdf_files = sorted(books_dir.rglob("*.pdf")) if books_dir.exists() else []
    ocr_applied_pages = 0
    ocr_unresolved_pages = 0
    embedded_images = 0
    extracted_images = 0
    ocr_missing: set[str] = set()

    for path in pdf_files:
        try:
            inspection = inspect_pdf_source(
                path,
                assets_dir=assets_dir,
                use_ocr=ocr_mode != "never",
            )
            identity = _identify_pdf(path, inspection)
            ocr_missing.update(inspection.get("ocr_missing", []))
            source_chunks = 0
            page_errors: list[str] = list(inspection.get("errors", []))
            for page in inspection["pages"]:
                text = page.get("text", "")
                if not text:
                    continue
                text_hash = dedupe_key(text)
                if text_hash in seen_content:
                    skipped_duplicates += 1
                    continue
                seen_content.add(text_hash)
                image_assets = [
                    {
                        "asset_path": image.get("asset_path", ""),
                        "page_number": image.get("page_number"),
                        "image_index": image.get("image_index"),
                        "width": image.get("width"),
                        "height": image.get("height"),
                        "nearby_text": image.get("nearby_text", ""),
                    }
                    for image in inspection.get("images", [])
                    if image.get("page_number") == page["page_number"]
                ]
                chunks = chunk_text(text)
                for i, chunk in enumerate(chunks, start=1):
                    metadata.append({
                        "chunk_id": chunk_id(scope.as_dict(), "book", relative_to_root(path), page["page_number"], i),
                        **scope.as_dict(),
                        "source_type": "book",
                        "source_filename": path.name,
                        "source_path": relative_to_root(path),
                        "source_url": "",
                        "page_number": page["page_number"],
                        "topic": identity["title"],
                        "chunk_text": chunk,
                        "ocr_used": page.get("ocr_used", False),
                        "ocr_status": page.get("ocr_status", ""),
                        "image_assets": image_assets,
                    })
                source_chunks += len(chunks)

            if source_chunks:
                documents += 1
            unresolved = inspection.get("pages_needing_ocr", 0)
            applied = sum(1 for page in inspection["pages"] if page.get("ocr_used"))
            ocr_applied_pages += applied
            ocr_unresolved_pages += unresolved
            embedded_images += inspection.get("embedded_images", 0)
            extracted_images += sum(1 for image in inspection.get("images", []) if image.get("saved"))
            if source_chunks and unresolved:
                status = "indexed_with_unresolved_ocr_pages"
            elif source_chunks:
                status = "indexed"
            elif unresolved:
                status = "ocr_unresolved"
            else:
                status = "empty"
                page_errors.append("No extractable text or OCR output.")
            source_records.append({
                "source_type": "book",
                "source_filename": path.name,
                "source_path": relative_to_root(path),
                "sha256": _file_sha256(path),
                "bytes": path.stat().st_size,
                "book_identity": identity,
                "page_count": inspection.get("page_count", 0),
                "searchable_text_pages": inspection.get("searchable_text_pages", 0),
                "scanned_or_image_pages": inspection.get("scanned_or_image_pages", 0),
                "pages_needing_ocr": unresolved,
                "ocr_applied_pages": applied,
                "empty_pages": inspection.get("empty_pages", 0),
                "embedded_images": inspection.get("embedded_images", 0),
                "images_saved": sum(1 for image in inspection.get("images", []) if image.get("saved")),
                "chunks": source_chunks,
                "ocr_available": inspection.get("ocr_available", False),
                "ocr_missing": inspection.get("ocr_missing", []),
                "status": status,
                "errors": page_errors,
            })
            if status in ("empty", "ocr_unresolved"):
                errors.append(f"{path.name}: {status}")
        except Exception as exc:
            errors.append(f"{path.name}: {exc}")
            source_records.append({
                "source_type": "book",
                "source_filename": path.name,
                "source_path": relative_to_root(path),
                "sha256": _file_sha256(path) if path.exists() else "",
                "status": "failed",
                "errors": [str(exc)],
            })

    summary = {
        "documents": documents,
        "chunks": len(metadata),
        "markdown_files": website_files + web_files,
        "website_files": website_files,
        "web_resource_files": web_files,
        "pdf_files": len(pdf_files),
        "duplicate_documents_skipped": skipped_duplicates,
        "embedded_images": embedded_images,
        "images_saved": extracted_images,
        "ocr": {
            "mode": ocr_mode,
            "available": not ocr_missing,
            "missing": sorted(ocr_missing),
            "pages_ocr_applied": ocr_applied_pages,
            "pages_unresolved": ocr_unresolved_pages,
        },
        "sources": source_records,
        "errors": errors,
    }
    return metadata, summary


def _sources_payload(scope: SubjectScope, summary: dict) -> dict:
    return {
        "scope": scope.as_dict(),
        "generated_at": _utcnow(),
        "knowledge_base_dir": relative_to_root(scope.kb_dir),
        "source_count": len(summary.get("sources", [])),
        "totals": {
            key: summary.get(key)
            for key in (
                "documents",
                "chunks",
                "markdown_files",
                "website_files",
                "web_resource_files",
                "pdf_files",
                "duplicate_documents_skipped",
                "embedded_images",
                "images_saved",
            )
        },
        "ocr": summary.get("ocr", {}),
        "image_policy": {
            "assets_dir": relative_to_root(scope.assets_dir),
            "linked_to_chunk_metadata": True,
            "visual_understanding": False,
        },
        "sources": summary.get("sources", []),
        "errors": summary.get("errors", []),
    }


def write_sources_inventory(scope: SubjectScope, summary: dict) -> Path:
    scope.sources_json_path.parent.mkdir(parents=True, exist_ok=True)
    payload = _sources_payload(scope, summary)
    tmp_path = scope.sources_json_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.replace(scope.sources_json_path)
    return scope.sources_json_path


def build_sources_inventory(
    scope: SubjectScope,
    website_dir: Path | None = None,
    books_dir: Path | None = None,
    web_resources_dir: Path | None = None,
    assets_dir: Path | None = None,
    ocr_mode: str = "auto",
) -> dict:
    ensure_scope_dirs(scope)
    _, summary = collect_chunks(
        scope,
        website_dir=website_dir,
        books_dir=books_dir,
        web_resources_dir=web_resources_dir,
        assets_dir=assets_dir,
        ocr_mode=ocr_mode,
    )
    path = write_sources_inventory(scope, summary)
    return {
        "status": "completed",
        "sources_path": relative_to_root(path),
        "source_count": len(summary.get("sources", [])),
        "totals": _sources_payload(scope, summary)["totals"],
        "ocr": summary.get("ocr", {}),
        "errors": summary.get("errors", []),
    }


def build_subject_index(
    scope: SubjectScope,
    overwrite: bool = False,
    website_dir: Path | None = None,
    books_dir: Path | None = None,
    web_resources_dir: Path | None = None,
    assets_dir: Path | None = None,
    ocr_mode: str = "auto",
    embed_texts_fn=None,
) -> dict:
    if not overwrite and (scope.index_path.exists() or scope.meta_path.exists() or scope.manifest_path.exists()):
        return {
            "status": "skipped",
            "reason": "Index already exists. Use --overwrite to replace it safely.",
        }
    ensure_scope_dirs(scope)
    metadata, summary = collect_chunks(
        scope,
        website_dir=website_dir,
        books_dir=books_dir,
        web_resources_dir=web_resources_dir,
        assets_dir=assets_dir,
        ocr_mode=ocr_mode,
    )
    sources_path = write_sources_inventory(scope, summary)
    if not metadata:
        return {
            "status": "empty",
            "reason": "No supported source files with extractable content were found.",
            "sources_path": relative_to_root(sources_path),
            **summary,
        }
    gc.collect()
    texts = [item["chunk_text"] for item in metadata]
    embeddings = (embed_texts_fn or embed_texts)(texts, EMBEDDING_MODEL_NAME)
    vectors = np.asarray(embeddings)
    if vectors.ndim != 2 or vectors.shape[0] != len(metadata) or vectors.shape[1] != EMBEDDING_DIMENSION:
        raise ValueError(f"Embeddings must be {len(metadata)}x{EMBEDDING_DIMENSION}, got {vectors.shape}")
    vectors = np.ascontiguousarray(vectors, dtype="float32")
    gc.collect()
    if overwrite:
        _backup_existing(scope)
    index = build_faiss_index(vectors)
    manifest_summary = {key: value for key, value in summary.items() if key != "sources"}
    manifest = _manifest(scope, {**manifest_summary, "chunk_count": len(metadata), "sources_path": relative_to_root(sources_path)})
    save_index(index, metadata, manifest, scope.index_path, scope.meta_path, scope.manifest_path)
    return {"status": "completed", "sources_path": relative_to_root(sources_path), **summary}


def retrieve(scope: SubjectScope, query: str, top_k: int = 5, embed_query_fn=None) -> dict:
    if not query.strip():
        return {"status": "empty_query", "results": []}
    index, metadata = _load_index_cached(scope.index_path, scope.meta_path)
    if index is None:
        return {
            "status": "index_missing",
            "message": f"No index found for {scope.subject}. Run the indexing command first.",
            "results": [],
        }
    vector = (embed_query_fn or default_embed_query)(query, EMBEDDING_MODEL_NAME)
    requested = max(top_k, 1)
    candidates = search(index, metadata, vector, candidate_count(requested))
    results = rerank_results(query, candidates, requested)
    if not results:
        return {"status": "no_results", "results": []}
    return {"status": "ok", "count": len(results), "results": results}


def load_manifest(scope: SubjectScope) -> dict:
    if not scope.manifest_path.exists():
        return {}
    return json.loads(scope.manifest_path.read_text(encoding="utf-8"))
