from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import shutil
from pathlib import Path

import pymupdf

from app.ingestion.extractor import extract_pdf
from .config import OCR_DPI, OCR_LANG, OCR_PAGE_MIN_CHARS, relative_to_root


def clean_text(text: str) -> str:
    text = text.replace("\u00a0", " ").replace("\u00b6", " ").replace("\u00c2", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def read_markdown_file(path: Path) -> tuple[str, dict[str, str]]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    lines = raw.splitlines()
    title = ""
    source_url = ""
    content_start = 0
    for i, line in enumerate(lines[:20]):
        stripped = line.strip()
        if not title and stripped.startswith("# "):
            title = stripped[2:].strip()
            content_start = i + 1
            continue
        if stripped.lower().startswith("> source:"):
            source_url = stripped.split(":", 1)[1].strip()
            content_start = max(content_start, i + 1)
            continue
        if stripped.lower().startswith("> crawled:"):
            content_start = max(content_start, i + 1)
            continue
        if not stripped and content_start == i:
            content_start = i + 1
    body = "\n".join(lines[content_start:]).strip() if content_start < len(lines) else raw.strip()
    return clean_text(body), {"title": title or path.stem, "source_url": source_url}


def _find_tesseract() -> str:
    found = shutil.which("tesseract")
    if found:
        return found
    candidates = [
        Path(os.environ.get("ProgramFiles", "")) / "Tesseract-OCR" / "tesseract.exe",
        Path(os.environ.get("ProgramFiles(x86)", "")) / "Tesseract-OCR" / "tesseract.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Tesseract-OCR" / "tesseract.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Tesseract-OCR" / "tesseract.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return ""


def _ocr_available() -> tuple[bool, list[str]]:
    missing = []
    for mod in ("pytesseract", "PIL"):
        if importlib.util.find_spec(mod) is None:
            missing.append(mod)
    if not _find_tesseract():
        missing.append("tesseract-binary")
    return (len(missing) == 0, missing)


def _ocr_page(page: pymupdf.Page) -> str:
    import pytesseract
    from PIL import Image

    tesseract = _find_tesseract()
    if tesseract:
        pytesseract.pytesseract.tesseract_cmd = tesseract
    pix = page.get_pixmap(dpi=OCR_DPI, alpha=False)
    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    return clean_text(pytesseract.image_to_string(img, lang=OCR_LANG) or "")


def _page_kind(text: str, image_count: int) -> str:
    if len(text.strip()) >= OCR_PAGE_MIN_CHARS:
        return "text"
    if image_count > 0:
        return "scanned_or_image"
    return "empty"


def _extract_page_images(doc: pymupdf.Document, page: pymupdf.Page, page_number: int, source_stem: str, assets_dir: Path | None) -> list[dict]:
    records = []
    seen_xrefs: set[int] = set()
    for img_index, img in enumerate(page.get_images(full=True), start=1):
        xref = int(img[0])
        if xref in seen_xrefs:
            continue
        seen_xrefs.add(xref)
        info = doc.extract_image(xref) or {}
        ext = (info.get("ext") or "png").lower()
        width = int(info.get("width") or 0)
        height = int(info.get("height") or 0)
        image_bytes = info.get("image") or b""
        sha1 = hashlib.sha1(image_bytes).hexdigest()[:12] if image_bytes else f"xref{xref}"
        filename = f"{source_stem}-p{page_number:04d}-img{img_index:02d}-{sha1}.{ext}"
        rel_path = ""
        saved = False
        if assets_dir is not None and image_bytes:
            out_dir = assets_dir / source_stem
            out_dir.mkdir(parents=True, exist_ok=True)
            out_path = out_dir / filename
            if not out_path.exists():
                out_path.write_bytes(image_bytes)
            rel_path = relative_to_root(out_path)
            saved = True
        records.append({
            "page_number": page_number,
            "image_index": img_index,
            "xref": xref,
            "width": width,
            "height": height,
            "ext": ext,
            "bytes": len(image_bytes),
            "sha1": sha1,
            "filename": filename,
            "asset_path": rel_path,
            "saved": saved,
        })
    return records


def _ocr_cache_file(cache_dir: Path | None, page_number: int) -> Path | None:
    if cache_dir is None:
        return None
    return cache_dir / f"page_{page_number:04d}.txt"


def inspect_pdf_source(path: Path, assets_dir: Path | None = None, use_ocr: bool = False) -> dict:
    doc = pymupdf.open(path)
    metadata = dict(doc.metadata or {})
    ocr_ok, ocr_missing = _ocr_available()
    ocr_cache_dir = assets_dir / path.stem / "ocr" if assets_dir is not None else None
    pages = []
    images = []
    errors = []
    try:
        for page_number, page in enumerate(doc, start=1):
            native_text = clean_text(page.get_text() or "")
            image_records = _extract_page_images(doc, page, page_number, path.stem, assets_dir)
            kind = _page_kind(native_text, len(image_records))
            text = native_text
            ocr_used = False
            ocr_status = "not_needed"
            if kind == "text":
                ocr_status = "skipped_has_text"
            elif use_ocr and kind != "text":
                cache_path = _ocr_cache_file(ocr_cache_dir, page_number)
                cached_text = ""
                if cache_path is not None and cache_path.exists():
                    cached_text = clean_text(cache_path.read_text(encoding="utf-8", errors="replace"))
                if cached_text:
                    text = cached_text
                    kind = "ocr_text"
                    ocr_used = True
                    ocr_status = "cached"
                elif ocr_ok:
                    try:
                        ocr_text = _ocr_page(page)
                        ocr_used = True
                        if ocr_text:
                            text = ocr_text
                            kind = "ocr_text"
                            ocr_status = "ok"
                            if cache_path is not None:
                                cache_path.parent.mkdir(parents=True, exist_ok=True)
                                cache_path.write_text(ocr_text, encoding="utf-8")
                        else:
                            ocr_status = "empty_result"
                    except Exception as exc:
                        ocr_status = f"error:{exc}"
                        errors.append(f"page {page_number} OCR: {exc}")
                else:
                    ocr_status = f"missing_dependencies:{','.join(ocr_missing)}"
            elif kind == "scanned_or_image":
                ocr_status = f"ocr_not_run_missing_dependencies:{','.join(ocr_missing)}" if not ocr_ok else "ocr_not_requested"
            elif kind == "empty":
                ocr_status = "empty_page"

            for rec in image_records:
                rec["nearby_text"] = text[:500]
                rec["page_kind"] = kind
            images.extend(image_records)
            pages.append({
                "page_number": page_number,
                "text": text,
                "native_text_chars": len(native_text),
                "text_chars": len(text),
                "kind": kind,
                "image_count": len(image_records),
                "ocr_used": ocr_used,
                "ocr_status": ocr_status,
            })
    finally:
        doc.close()

    searchable = [p for p in pages if p["kind"] == "text"]
    scanned = [p for p in pages if p["kind"] in ("scanned_or_image", "ocr_text") and p["native_text_chars"] < OCR_PAGE_MIN_CHARS]
    ocr_needed = [p for p in pages if p["native_text_chars"] < OCR_PAGE_MIN_CHARS and p["image_count"] > 0 and not p["ocr_used"]]
    empty = [p for p in pages if p["kind"] == "empty"]
    return {
        "file": path.name,
        "path": str(path),
        "metadata": metadata,
        "page_count": len(pages),
        "pages": pages,
        "images": images,
        "searchable_text_pages": len(searchable),
        "scanned_or_image_pages": len(scanned),
        "pages_needing_ocr": len(ocr_needed),
        "empty_pages": len(empty),
        "embedded_images": len(images),
        "ocr_available": ocr_ok,
        "ocr_missing": ocr_missing,
        "errors": errors,
    }


def read_pdf_pages(path: Path) -> list[dict]:
    # Backward-compatible text-only API used by existing tests/code.
    result = extract_pdf(path)
    if result.status == "failed":
        raise RuntimeError(result.error or "PDF extraction failed.")
    pages = []
    for page in result.pages:
        text = clean_text(page.text)
        if text:
            pages.append({"page_number": page.page_number, "text": text})
    if pages:
        return pages
    # Fallback for scanned/image PDFs: return no text pages (caller reports no extractable text).
    inspection = inspect_pdf_source(path, assets_dir=None, use_ocr=False)
    out = []
    for page in inspection["pages"]:
        if page["text"]:
            out.append({"page_number": page["page_number"], "text": page["text"]})
    return out
