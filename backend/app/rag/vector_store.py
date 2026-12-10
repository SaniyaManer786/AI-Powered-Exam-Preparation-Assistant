from __future__ import annotations

import json
from pathlib import Path

import numpy as np


def build_faiss_index(embeddings: np.ndarray):
    try:
        import faiss
    except ImportError as exc:
        raise RuntimeError("faiss-cpu is required for RAG indexing/search.") from exc
    if embeddings.ndim != 2:
        raise ValueError("embeddings must be 2D")
    vectors = np.asarray(embeddings, dtype="float32")
    index = faiss.IndexFlatL2(vectors.shape[1])
    index.add(vectors)
    return index


def save_index(index, metadata: list[dict], manifest: dict, index_path: Path, meta_path: Path, manifest_path: Path) -> None:
    import faiss

    index_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_index = index_path.with_suffix(".faiss.tmp")
    tmp_meta = meta_path.with_suffix(".json.tmp")
    tmp_manifest = manifest_path.with_suffix(".json.tmp")
    faiss.write_index(index, str(tmp_index))
    tmp_meta.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_index.replace(index_path)
    tmp_meta.replace(meta_path)
    tmp_manifest.replace(manifest_path)


def load_index(index_path: Path, meta_path: Path):
    import faiss

    if not index_path.exists() or not meta_path.exists():
        return None, None
    index = faiss.read_index(str(index_path))
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    return index, metadata


def search(index, metadata: list[dict], query_vector: np.ndarray, top_k: int) -> list[dict]:
    if index is None or not metadata:
        return []
    vector = np.asarray(query_vector, dtype="float32").reshape(1, -1)
    k = min(max(top_k, 1), len(metadata))
    distances, indices = index.search(vector, k)
    results = []
    for rank, (idx, distance) in enumerate(zip(indices[0], distances[0]), start=1):
        if idx < 0 or idx >= len(metadata):
            continue
        item = dict(metadata[idx])
        item["rank"] = rank
        item["distance"] = float(distance)
        item["similarity"] = 1.0 / (1.0 + float(distance))
        item["similarity_note"] = "derived_from_l2_distance"
        results.append(item)
    return results
