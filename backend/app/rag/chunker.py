from __future__ import annotations

import re
import hashlib

from .config import CHUNK_SIZE, CHUNK_OVERLAP

_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+|\n{2,}")


def _sentence_chunks(text: str, chunk_size: int, overlap: int) -> list[str]:
    spans: list[tuple[int, int]] = []
    start = 0
    for match in _SENTENCE_BOUNDARY.finditer(text):
        end = match.start()
        if end > start:
            spans.append((start, end))
        start = match.end()
    if start < len(text):
        spans.append((start, len(text)))
    if len(spans) < 2 or any(end - begin > chunk_size for begin, end in spans):
        return []

    chunks: list[str] = []
    start_index = 0
    while start_index < len(spans):
        end_index = start_index
        while (
            end_index < len(spans)
            and spans[end_index][1] - spans[start_index][0] <= chunk_size
        ):
            end_index += 1
        chunk = text[spans[start_index][0]:spans[end_index - 1][1]].strip()
        if chunk:
            chunks.append(chunk)
        if end_index >= len(spans):
            break
        next_index = end_index
        while (
            next_index > start_index
            and spans[end_index - 1][1] - spans[next_index - 1][0] < overlap
        ):
            next_index -= 1
        start_index = next_index if next_index > start_index else start_index + 1
    return chunks


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    if chunk_size <= overlap:
        raise ValueError("chunk_size must be greater than overlap")
    text = text.strip()
    if not text:
        return []
    sentence_chunks = _sentence_chunks(text, chunk_size, overlap)
    if sentence_chunks:
        return sentence_chunks
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            candidates = [
                text.rfind(". ", start, end),
                text.rfind("? ", start, end),
                text.rfind("! ", start, end),
                text.rfind("\n", start, end),
            ]
            cut = max(candidates)
            min_cut = start + max(overlap, chunk_size // 2)
            if cut >= min_cut:
                end = cut + 1
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def dedupe_key(text: str) -> str:
    normalized = re.sub(r"\W+", " ", text.lower()).strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def chunk_id(scope: dict[str, str], source_type: str, filename: str, page: int | None, index: int) -> str:
    base = "|".join(
        [
            scope["department"],
            scope["degree"],
            scope["semester"],
            scope["subject"],
            source_type,
            filename,
            str(page or ""),
            str(index),
        ]
    )
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:20]
