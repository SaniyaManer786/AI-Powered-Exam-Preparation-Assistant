from __future__ import annotations

import re

STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "between",
    "by",
    "can",
    "choose",
    "chosen",
    "compare",
    "describe",
    "did",
    "difference",
    "do",
    "does",
    "explain",
    "for",
    "from",
    "how",
    "in",
    "is",
    "it",
    "its",
    "main",
    "of",
    "on",
    "or",
    "role",
    "that",
    "the",
    "these",
    "this",
    "those",
    "to",
    "use",
    "used",
    "was",
    "were",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "with",
    "work",
    "works",
}

SHORT_CHUNK_CHARS = 80
SHORT_CHUNK_PENALTY = 0.04
EXACT_PHRASE_BOOST = 0.06
LEAD_PHRASE_BOOST = 0.10
LEAD_WINDOW_CHARS = 160
SECTION_TITLE_BOOST = 0.06
MAX_PER_SOURCE_PAGE = 2
CANDIDATE_MULTIPLIER = 4


def candidate_count(top_k: int) -> int:
    return max(top_k * CANDIDATE_MULTIPLIER, top_k + 10)


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _stem(token: str) -> str:
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def _content_tokens(text: str) -> list[str]:
    tokens = []
    for token in _normalize(text).split():
        if token in STOPWORDS:
            continue
        tokens.append(_stem(token))
    return tokens


def _longest_contiguous_match(query_tokens: list[str], chunk_tokens: list[str]) -> int:
    if not query_tokens or not chunk_tokens:
        return 0
    best = 0
    for query_start in range(len(query_tokens)):
        for chunk_start in range(len(chunk_tokens)):
            length = 0
            while (
                query_start + length < len(query_tokens)
                and chunk_start + length < len(chunk_tokens)
                and query_tokens[query_start + length] == chunk_tokens[chunk_start + length]
            ):
                length += 1
            best = max(best, length)
    return best


def _looks_like_heading(line: str) -> bool:
    if line.startswith("#"):
        return True
    if re.match(r"^\d+(?:\.\d+)*\.?\s+", line):
        return True
    return len(line) <= 80 and not re.search(r"[.!?;:]\s*$", line)


def _section_title_tokens(text: str) -> list[str]:
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if len(line) <= 120 and _looks_like_heading(line):
            return _content_tokens(line)
        break
    heading = re.match(r"^\s*(?:#{1,6}\s*|\d+(?:\.\d+)*\.?\s+)", text)
    if heading:
        segment = text[heading.end():heading.end() + 120].strip()
        return _content_tokens(segment)
    return []


def _prepare_result(query_tokens: list[str], result: dict) -> dict:
    row = dict(result)
    text = str(row.get("chunk_text") or "")
    chunk_tokens = _content_tokens(text)
    lead_tokens = _content_tokens(text[:LEAD_WINDOW_CHARS])
    title_tokens = _section_title_tokens(text)
    match_length = _longest_contiguous_match(query_tokens, chunk_tokens)
    lead_match_length = _longest_contiguous_match(query_tokens, lead_tokens)
    title_match_length = _longest_contiguous_match(query_tokens, title_tokens)
    title_extra_count = len(
        {
            token
            for token in title_tokens
            if not token.isdigit() and token not in query_tokens
        }
    )
    row["retrieval_rank"] = row.get("rank")
    row["base_similarity"] = float(row.get("similarity") or 0.0)
    row["_chunk_tokens"] = chunk_tokens
    row["_phrase_match_length"] = match_length
    row["_lead_match_length"] = lead_match_length
    row["_title_match_length"] = title_match_length
    row["_title_extra_count"] = title_extra_count
    return row


def rerank_results(
    query: str,
    results: list[dict],
    top_k: int,
    max_per_source_page: int = MAX_PER_SOURCE_PAGE,
) -> list[dict]:
    if not results:
        return []
    query_tokens = _content_tokens(query)
    prepared = [_prepare_result(query_tokens, result) for result in results]
    max_match_length = max((row["_phrase_match_length"] for row in prepared), default=0)
    match_threshold = 3 if max_match_length >= 3 else 2
    phrase_boost_eligible = max_match_length >= match_threshold

    for row in prepared:
        adjustments = {
            "exact_phrase_boost": 0.0,
            "lead_phrase_boost": 0.0,
            "section_title_boost": 0.0,
            "short_chunk_penalty": 0.0,
        }
        score = row["base_similarity"]
        if phrase_boost_eligible and row["_phrase_match_length"] >= match_threshold:
            adjustments["exact_phrase_boost"] = EXACT_PHRASE_BOOST
            score += EXACT_PHRASE_BOOST
            if row["_lead_match_length"] >= match_threshold:
                adjustments["lead_phrase_boost"] = LEAD_PHRASE_BOOST
                score += LEAD_PHRASE_BOOST
            if len(row.get("chunk_text") or "") >= SHORT_CHUNK_CHARS:
                if (
                    row["_title_match_length"] >= match_threshold
                    and row["_title_extra_count"] <= 2
                ):
                    adjustments["section_title_boost"] = SECTION_TITLE_BOOST
                    score += SECTION_TITLE_BOOST
        if len(row.get("chunk_text") or "") < SHORT_CHUNK_CHARS:
            adjustments["short_chunk_penalty"] = -SHORT_CHUNK_PENALTY
            score -= SHORT_CHUNK_PENALTY
        row["ranking_score"] = round(score, 6)
        row["ranking_adjustments"] = adjustments

    prepared.sort(key=lambda row: (-row["ranking_score"], row.get("retrieval_rank", 0)))

    selected = []
    counts: dict[tuple[str, int], int] = {}
    for row in prepared:
        page = row.get("page_number")
        key = (str(row.get("source_filename") or ""), page)
        if page is not None and counts.get(key, 0) >= max_per_source_page:
            continue
        selected.append(row)
        if page is not None:
            counts[key] = counts.get(key, 0) + 1
        if len(selected) >= top_k:
            break

    for rank, row in enumerate(selected, start=1):
        row["rank"] = rank
        row.pop("_chunk_tokens", None)
        row.pop("_phrase_match_length", None)
        row.pop("_lead_match_length", None)
        row.pop("_title_match_length", None)
        row.pop("_title_extra_count", None)
    return selected
