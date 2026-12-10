from __future__ import annotations

import hashlib
import re
import time
from datetime import datetime, timezone
from urllib import robotparser
from urllib.parse import urldefrag, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from app.rag.config import SubjectScope, ensure_scope_dirs
from app.rag.loader import read_markdown_file



DEFAULT_USER_AGENT = "ExamPrepRAGBot/1.0"
EXCLUDED_EXTENSIONS = (".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".zip", ".mp4", ".mp3")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def slugify(text: str) -> str:
    text = re.sub(r"[^A-Za-z0-9]+", "-", text.lower()).strip("-")
    return text[:80] or "page"


def clean_text(text: str) -> str:
    text = re.sub(r"\u00a0", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def content_fingerprint(content: str) -> str:
    return hashlib.sha256(clean_text(content).encode("utf-8")).hexdigest()



def extract_page(html: str, base_url: str) -> tuple[str, str, list[str]]:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header", "aside", "form", "iframe"]):
        tag.decompose()
    title = (soup.title.string or "").strip() if soup.title and soup.title.string else urlparse(base_url).path.strip("/") or base_url
    main = soup.find("main") or soup.find("article") or soup.body or soup
    blocks = []
    for el in main.find_all(["h1", "h2", "h3", "h4", "p", "li", "pre", "code", "table"], recursive=True):
        text = clean_text(el.get_text(" ", strip=True))
        if len(text) < 2:
            continue
        if el.name in ("h1", "h2", "h3", "h4"):
            level = int(el.name[1])
            blocks.append("#" * level + " " + text)
        elif el.name == "li":
            blocks.append("- " + text)
        elif el.name in ("pre", "code"):
            if "\n" in text:
                blocks.append("```\n" + text + "\n```")
            else:
                blocks.append(text)
        else:
            blocks.append(text)
    # dedupe adjacent blocks
    deduped = []
    for block in blocks:
        if not deduped or deduped[-1] != block:
            deduped.append(block)
    content = clean_text("\n\n".join(deduped))
    links = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith(("mailto:", "javascript:", "tel:")):
            continue
        absolute, _ = urldefrag(urljoin(base_url, href))
        links.append(absolute)
    return title, content, links


def allowed_by_robots(url: str, user_agent: str, cache: dict[str, robotparser.RobotFileParser]) -> bool:
    parsed = urlparse(url)
    base = f"{parsed.scheme}://{parsed.netloc}"
    rp = cache.get(base)
    if rp is None:
        rp = robotparser.RobotFileParser()
        rp.set_url(urljoin(base, "/robots.txt"))
        try:
            rp.read()
        except Exception:
            # if robots cannot be read, default to allowing public pages; caller still respects terms/errors
            rp = robotparser.RobotFileParser()
            rp.parse([])
        cache[base] = rp
    try:
        return rp.can_fetch(user_agent, url)
    except Exception:
        return False


def normalize_url(url: str) -> str:
    clean, _ = urldefrag(url)
    parsed = urlparse(clean)
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    path = re.sub(r"/+", "/", parsed.path or "/")
    if path != "/" and path.endswith("/"):
        path = path[:-1]
    return parsed._replace(scheme=scheme, netloc=netloc, path=path, params="", query=parsed.query, fragment="").geturl()


def same_domain(url: str, allowed_netlocs: set[str]) -> bool:
    return urlparse(url).netloc.lower() in allowed_netlocs


def seed_path_prefixes(urls: list[str]) -> set[str]:
    prefixes: set[str] = set()
    for url in urls:
        path = urlparse(url).path or "/"
        if not path.endswith("/"):
            path = path.rsplit("/", 1)[0] + "/"
        prefixes.add(path)
    return prefixes


def path_allowed(url: str, prefixes: set[str]) -> bool:
    if not prefixes:
        return True
    path = urlparse(url).path or "/"
    return any(path == prefix.rstrip("/") or path.startswith(prefix) for prefix in prefixes)


def crawl_urls(
    urls: list[str],
    scope: SubjectScope,
    max_pages: int = 20,
    max_depth: int = 1,
    delay_seconds: float = 1.0,
    timeout_seconds: int = 20,
    overwrite: bool = False,
    user_agent: str = DEFAULT_USER_AGENT,
    path_prefixes: list[str] | None = None,
) -> dict:
    if not urls:
        raise ValueError("At least one URL is required.")
    ensure_scope_dirs(scope)
    if not scope.website_dir.exists():
        raise FileNotFoundError(f"Website folder not found: {scope.website_dir}")
    session = requests.Session()
    session.headers.update({"User-Agent": user_agent})
    robots_cache: dict[str, robotparser.RobotFileParser] = {}
    allowed_netlocs = {urlparse(u).netloc.lower() for u in urls}
    allowed_prefixes = set(path_prefixes) if path_prefixes else seed_path_prefixes(urls)
    queue: list[tuple[str, int]] = []
    seen: set[str] = set()
    for url in urls:
        normalized = normalize_url(url)
        if not same_domain(normalized, allowed_netlocs):
            continue
        queue.append((normalized, 0))
        seen.add(normalized)

    saved = []
    skipped = []
    errors = []
    content_hashes: set[str] = set()
    # Load existing Markdown bodies so reruns do not duplicate the same page.
    for existing in scope.website_dir.rglob("*.md"):
        try:
            text, _ = read_markdown_file(existing)
            content_hashes.add(content_fingerprint(text))
        except Exception:
            pass


    pages_crawled = 0
    while queue and pages_crawled < max_pages:
        url, depth = queue.pop(0)
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            skipped.append({"url": url, "reason": "unsupported_scheme"})
            continue
        if any(parsed.path.lower().endswith(ext) for ext in EXCLUDED_EXTENSIONS):
            skipped.append({"url": url, "reason": "non_html_extension"})
            continue
        if not allowed_by_robots(url, user_agent, robots_cache):
            skipped.append({"url": url, "reason": "robots_disallowed"})
            continue
        try:
            resp = session.get(url, timeout=timeout_seconds, allow_redirects=True)
            content_type = resp.headers.get("content-type", "")
            if resp.status_code != 200 or "text/html" not in content_type.lower():
                skipped.append({"url": url, "reason": f"http_{resp.status_code}_{content_type}"})
                continue
            final_url = normalize_url(resp.url)
            if not same_domain(final_url, allowed_netlocs):
                skipped.append({"url": url, "reason": "redirected_outside_domain"})
                continue
            if not path_allowed(final_url, allowed_prefixes):
                skipped.append({"url": url, "reason": "redirected_outside_path"})
                continue
            title, content, links = extract_page(resp.text, final_url)
            if len(content) < 120:
                skipped.append({"url": final_url, "reason": "too_little_content"})
                continue
            content_hash = content_fingerprint(content)
            if content_hash in content_hashes:
                skipped.append({"url": final_url, "reason": "duplicate_content"})
                continue
            content_hashes.add(content_hash)
            name = f"{slugify(title)}-{hashlib.sha256(final_url.encode('utf-8')).hexdigest()[:10]}.md"
            out_path = scope.website_dir / name
            if out_path.exists() and not overwrite:
                skipped.append({"url": final_url, "reason": "file_exists"})
            else:
                markdown = (
                    f"# {title}\n\n"
                    f"> Source: {final_url}\n\n"
                    f"> Crawled: {_now()}\n\n"
                    f"{content}\n"
                )
                out_path.write_text(markdown, encoding="utf-8")
                saved.append({"url": final_url, "file": str(out_path), "title": title})

            pages_crawled += 1

            if depth < max_depth:
                for link in links:
                    normalized = normalize_url(link)
                    if normalized in seen:
                        continue
                    if not same_domain(normalized, allowed_netlocs):
                        continue
                    if not path_allowed(normalized, allowed_prefixes):
                        continue
                    if any(urlparse(normalized).path.lower().endswith(ext) for ext in EXCLUDED_EXTENSIONS):
                        continue
                    seen.add(normalized)
                    queue.append((normalized, depth + 1))
            if delay_seconds > 0 and queue and pages_crawled < max_pages:
                time.sleep(delay_seconds)
        except Exception as exc:
            errors.append({"url": url, "error": str(exc)})
    return {
        "status": "completed",
        "scope": scope.as_dict(),
        "saved_count": len(saved),
        "skipped_count": len(skipped),
        "error_count": len(errors),
        "saved": saved,
        "skipped": skipped,
        "errors": errors,
        "website_dir": str(scope.website_dir),
    }

