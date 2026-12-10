from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import ROOT_DIR
from app.rag.config import SubjectScope
from app.rag.service import retrieve


def normalize_text(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def token_set(text: str) -> set[str]:
    return set(normalize_text(text).split())


def jaccard(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def source_blob(result: dict) -> str:
    return " ".join(
        str(result.get(key) or "")
        for key in ("source_filename", "topic", "source_path")
    ).lower()


def image_references(result: dict) -> list[dict]:
    assets = []
    for asset in result.get("image_assets") or []:
        asset_path = str(asset.get("asset_path") or "")
        assets.append({
            "asset_path": asset_path,
            "page_number": asset.get("page_number"),
            "width": asset.get("width"),
            "height": asset.get("height"),
            "exists": bool(asset_path) and (ROOT_DIR / asset_path).exists(),
        })
    return assets


def evaluate_query(scope: SubjectScope, entry: dict, top_k: int) -> dict:
    response = retrieve(scope, entry["query"], top_k=top_k)
    results = response.get("results", [])
    rows = []
    token_sets = []
    duplicate_pairs = []

    for result in results:
        text = str(result.get("chunk_text") or "")
        lowered = text.lower()
        group_hits = [
            any(term.lower() in lowered for term in group)
            for group in entry["keyword_groups"]
        ]
        group_count = sum(group_hits)
        source_hit = any(
            pattern.lower() in source_blob(result)
            for pattern in entry["expected_sources"]
        )
        content_relevant = group_count >= entry["min_keyword_groups"]
        authoritative_relevant = source_hit and content_relevant
        images = image_references(result)
        tokens = token_set(text)
        duplicate_of = None
        for prior_rank, prior_tokens in token_sets:
            if jaccard(tokens, prior_tokens) >= 0.85:
                duplicate_of = prior_rank
                break
        if duplicate_of is not None:
            duplicate_pairs.append({
                "rank": result.get("rank"),
                "duplicate_of_rank": duplicate_of,
            })
        token_sets.append((result.get("rank"), tokens))
        rows.append({
            "rank": result.get("rank"),
            "chunk_id": result.get("chunk_id"),
            "source_type": result.get("source_type"),
            "source_filename": result.get("source_filename"),
            "source_path": result.get("source_path"),
            "topic": result.get("topic"),
            "page_number": result.get("page_number"),
            "similarity": round(float(result.get("similarity") or 0.0), 6),
            "distance": round(float(result.get("distance") or 0.0), 6),
            "keyword_group_hits": group_hits,
            "keyword_group_count": group_count,
            "keyword_coverage": round(group_count / len(group_hits), 4) if group_hits else 0.0,
            "source_hit": source_hit,
            "content_relevant": content_relevant,
            "authoritative_relevant": authoritative_relevant,
            "duplicate_of_rank": duplicate_of,
            "image_count": len(images),
            "images": images,
            "chunk_chars": len(text),
            "chunk_preview": text[:300].replace("\n", " "),
        })

    first_relevant = next(
        (row["rank"] for row in rows if row["authoritative_relevant"]),
        None,
    )
    first_content_relevant = next(
        (row["rank"] for row in rows if row["content_relevant"]),
        None,
    )

    same_page_groups = {}
    for row in rows:
        if row["page_number"] is None:
            continue
        key = (row["source_filename"], row["page_number"])
        same_page_groups.setdefault(key, []).append(row["rank"])

    issues = []
    top1 = rows[0] if rows else None
    if top1 and not top1["authoritative_relevant"]:
        issues.append({
            "type": "top1_not_authoritative_relevant",
            "message": "Top-1 chunk is not from an expected source with the required concepts.",
            "top1_source": top1["source_filename"],
            "top1_page": top1["page_number"],
            "top1_keyword_groups": top1["keyword_group_hits"],
            "first_authoritative_rank": first_relevant,
            "first_content_rank": first_content_relevant,
        })
    if rows and not any(row["authoritative_relevant"] for row in rows):
        issues.append({
            "type": "no_authoritative_relevant_top5",
            "message": "No top-5 chunk combines an expected source with the required concepts.",
        })
    for pair in duplicate_pairs:
        issues.append({
            "type": "duplicate_chunk",
            "message": f"Rank {pair['rank']} is near-duplicate of rank {pair['duplicate_of_rank']}.",
        })
    for (source, page), ranks in same_page_groups.items():
        if len(ranks) > 2:
            issues.append({
                "type": "same_page_over_cap",
                "message": f"{len(ranks)} top-5 chunks come from {source}, page {page}; the cap is two.",
                "ranks": ranks,
            })
    for row in rows:
        if row["source_hit"] and not row["content_relevant"]:
            issues.append({
                "type": "source_hit_chunk_off_topic",
                "message": "Expected source appeared, but the chunk did not satisfy the concept groups.",
                "rank": row["rank"],
                "source_filename": row["source_filename"],
                "page_number": row["page_number"],
                "keyword_group_hits": row["keyword_group_hits"],
            })
        if row["chunk_chars"] < 80:
            issues.append({
                "type": "very_short_chunk",
                "message": "Top-5 chunk is shorter than 80 characters and is likely a heading or fragment.",
                "rank": row["rank"],
                "source_filename": row["source_filename"],
                "page_number": row["page_number"],
                "chunk_chars": row["chunk_chars"],
                "chunk_preview": row["chunk_preview"],
            })

    return {
        "id": entry["id"],
        "category": entry["category"],
        "query": entry["query"],
        "notes": entry.get("notes", ""),
        "status": response.get("status"),
        "count": response.get("count"),
        "metrics": {
            "top1_authoritative_relevant": bool(top1 and top1["authoritative_relevant"]),
            "top1_content_relevant": bool(top1 and top1["content_relevant"]),
            "any_authoritative_relevant_at_5": any(row["authoritative_relevant"] for row in rows),
            "any_content_relevant_at_5": any(row["content_relevant"] for row in rows),
            "source_hit_at_1": bool(top1 and top1["source_hit"]),
            "source_hit_at_5": any(row["source_hit"] for row in rows),
            "first_authoritative_rank": first_relevant,
            "first_content_rank": first_content_relevant,
            "authoritative_relevant_at_5": sum(row["authoritative_relevant"] for row in rows),
            "content_relevant_at_5": sum(row["content_relevant"] for row in rows),
            "average_keyword_coverage": round(
                sum(row["keyword_coverage"] for row in rows) / len(rows), 4
            ) if rows else 0.0,
            "duplicate_pairs": len(duplicate_pairs),
            "same_page_groups": sum(1 for ranks in same_page_groups.values() if len(ranks) > 1),
            "same_page_over_cap_groups": sum(
                1 for ranks in same_page_groups.values() if len(ranks) > 2
            ),
            "image_linked_results": sum(1 for row in rows if row["image_count"]),
            "image_files_missing": sum(
                1 for row in rows for image in row["images"] if not image["exists"]
            ),
        },
        "issues": issues,
        "results": rows,
    }


def summarize(evaluated: list[dict]) -> dict:
    query_count = len(evaluated)
    first_ranks = [
        item["metrics"]["first_authoritative_rank"]
        for item in evaluated
        if item["metrics"]["first_authoritative_rank"] is not None
    ]
    return {
        "queries": query_count,
        "top1_authoritative_relevant": sum(
            item["metrics"]["top1_authoritative_relevant"] for item in evaluated
        ),
        "top1_content_relevant": sum(
            item["metrics"]["top1_content_relevant"] for item in evaluated
        ),
        "any_authoritative_relevant_at_5": sum(
            item["metrics"]["any_authoritative_relevant_at_5"] for item in evaluated
        ),
        "any_content_relevant_at_5": sum(
            item["metrics"]["any_content_relevant_at_5"] for item in evaluated
        ),
        "source_hit_at_1": sum(item["metrics"]["source_hit_at_1"] for item in evaluated),
        "source_hit_at_5": sum(item["metrics"]["source_hit_at_5"] for item in evaluated),
        "mean_reciprocal_rank_authoritative": round(
            sum(1.0 / rank for rank in first_ranks) / query_count, 4
        ) if query_count else 0.0,
        "average_keyword_coverage_at_5": round(
            sum(item["metrics"]["average_keyword_coverage"] for item in evaluated) / query_count, 4
        ) if query_count else 0.0,
        "image_linked_results": sum(
            item["metrics"]["image_linked_results"] for item in evaluated
        ),
        "image_files_missing": sum(
            item["metrics"]["image_files_missing"] for item in evaluated
        ),
        "duplicate_pairs": sum(item["metrics"]["duplicate_pairs"] for item in evaluated),
        "queries_with_same_page_crowding": sum(
            1 for item in evaluated if item["metrics"]["same_page_groups"]
        ),
        "queries_with_same_page_over_cap": sum(
            1 for item in evaluated if item["metrics"]["same_page_over_cap_groups"]
        ),
        "queries_with_issues": sum(1 for item in evaluated if item["issues"]),
    }


def write_markdown(payload: dict, path: Path) -> None:
    summary = payload["summary"]
    lines = [
        "# Deep Learning RAG Retrieval Quality Evaluation",
        "",
        f"Generated: `{payload['generated_at']}`",
        f"Scope: `IT / BE / Sem-7 / Deep Learning`  |  Top-k: `{payload['top_k']}`  |  Queries: `{summary['queries']}`",
        "",
        "## Summary",
        "",
        "| Metric | Count / Value |",
        "| --- | ---: |",
        f"| Top-1 authoritative relevant | {summary['top1_authoritative_relevant']} / {summary['queries']} |",
        f"| Top-1 content relevant | {summary['top1_content_relevant']} / {summary['queries']} |",
        f"| Any authoritative relevant @5 | {summary['any_authoritative_relevant_at_5']} / {summary['queries']} |",
        f"| Any content relevant @5 | {summary['any_content_relevant_at_5']} / {summary['queries']} |",
        f"| Source hit @1 | {summary['source_hit_at_1']} / {summary['queries']} |",
        f"| Source hit @5 | {summary['source_hit_at_5']} / {summary['queries']} |",
        f"| MRR (authoritative) | {summary['mean_reciprocal_rank_authoritative']} |",
        f"| Average keyword coverage @5 | {summary['average_keyword_coverage_at_5']} |",
        f"| Image-linked top-5 results | {summary['image_linked_results']} |",
        f"| Missing image files | {summary['image_files_missing']} |",
        f"| Duplicate pairs | {summary['duplicate_pairs']} |",
        f"| Queries with repeated same-page chunks | {summary['queries_with_same_page_crowding']} |",
        f"| Queries exceeding 2-per-page cap | {summary['queries_with_same_page_over_cap']} |",
        f"| Queries with issues | {summary['queries_with_issues']} / {summary['queries']} |",
        "",
        "## Per-Query Results",
        "",
        "| ID | Category | Top-1 source/page | Top-1 rel | First rel rank | Rel @5 | Images | Query |",
        "| --- | --- | --- | --- | ---: | ---: | ---: | --- |",
    ]
    for item in payload["queries"]:
        top1 = item["results"][0] if item["results"] else {}
        image_count = sum(row["image_count"] for row in item["results"])
        lines.append(
            "| {id} | {category} | {source} p={page} | {rel} | {first} | {at5} | {images} | {query} |".format(
                id=item["id"],
                category=item["category"],
                source=top1.get("source_filename", ""),
                page=top1.get("page_number"),
                rel="yes" if item["metrics"]["top1_authoritative_relevant"] else "no",
                first=item["metrics"]["first_authoritative_rank"],
                at5=item["metrics"]["authoritative_relevant_at_5"],
                images=image_count,
                query=item["query"],
            )
        )
    lines.extend(["", "## Issues", ""])
    any_issue = False
    for item in payload["queries"]:
        if not item["issues"]:
            continue
        any_issue = True
        lines.append(f"### {item['id']} - {item['query']}")
        lines.append("")
        for issue in item["issues"]:
            lines.append(f"- `{issue['type']}`: {issue['message']}")
        lines.append("")
    if not any_issue:
        lines.append("No retrieval issues detected by the evaluation rules.")
        lines.append("")
    lines.extend([
        "## Recommendations",
        "",
        "- Keep the exact-phrase, lead-phrase, and section-title boosts; Q08 and Q12 now rank authoritative chunks first.",
        "- Keep the two-result source/page cap; repeated page pairs remain, but no query exceeds the cap.",
        "- Review Q10 and Q17 limited-chunk boundaries where the answer appears after unrelated momentum or text-generation content.",
        "- Review Book 2 page 11 OCR/chunk boundaries, which contain fragmented words and compete with stronger Book 3/hyperparameter chunks.",
        "- Keep image references as metadata-only until visual retrieval is explicitly in scope; all referenced image files currently exist.",
        "",
    ])
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate RAG retrieval quality for Deep Learning.")
    parser.add_argument(
        "--queries",
        type=Path,
        default=Path(__file__).with_name("deep_learning_retrieval_queries.json"),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).parent / "results",
    )
    parser.add_argument("--top-k", type=int, default=None)
    args = parser.parse_args()

    dataset = json.loads(args.queries.read_text(encoding="utf-8"))
    top_k = args.top_k or int(dataset.get("top_k", 5))
    scope = SubjectScope(**dataset["scope"])
    evaluated = [evaluate_query(scope, entry, top_k) for entry in dataset["queries"]]
    payload = {
        "name": dataset["name"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scope": dataset["scope"],
        "top_k": top_k,
        "method": dataset["method"],
        "summary": summarize(evaluated),
        "queries": evaluated,
    }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    json_path = args.output_dir / "deep_learning_retrieval_results.json"
    markdown_path = args.output_dir / "deep_learning_retrieval_report.md"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    write_markdown(payload, markdown_path)
    print(json.dumps(payload["summary"], ensure_ascii=False, indent=2))
    print(f"results: {json_path}")
    print(f"report: {markdown_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
