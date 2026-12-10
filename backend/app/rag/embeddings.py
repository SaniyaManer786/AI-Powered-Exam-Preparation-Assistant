from __future__ import annotations

import os
import threading

import numpy as np

from .config import EMBEDDING_BATCH_SIZE

_model = None
_model_name = None
_model_lock = threading.Lock()


def get_embedding_model(model_name: str):
    """Lazily load a CPU-only SentenceTransformer once and reuse it."""
    global _model, _model_name
    if _model is not None and _model_name == model_name:
        return _model
    with _model_lock:
        if _model is not None and _model_name == model_name:
            return _model
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "sentence-transformers is required for RAG indexing/retrieval."
            ) from exc
        _model = SentenceTransformer(model_name, device="cpu", local_files_only=True)
        _model_name = model_name
        return _model


def embed_texts(texts: list[str], model_name: str, batch_size: int = EMBEDDING_BATCH_SIZE):
    model = get_embedding_model(model_name)
    if not texts:
        return np.empty((0, 0), dtype="float32")
    batches = []
    for start in range(0, len(texts), batch_size):
        batches.append(
            model.encode(
                texts[start:start + batch_size],
                show_progress_bar=False,
                convert_to_numpy=True,
            )
        )
    return np.vstack(batches)


def embed_query(text: str, model_name: str):
    return embed_texts([text], model_name)[0]
