import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pymupdf

from app.rag.chunker import chunk_text, dedupe_key
from app.rag.config import EMBEDDING_DIMENSION, SubjectScope
from app.rag.crawler import crawl_urls, extract_page, normalize_url, path_allowed, seed_path_prefixes, slugify
from app.rag.loader import read_markdown_file, read_pdf_pages
from app.rag.service import build_sources_inventory, build_subject_index, collect_chunks, retrieve
from app.rag.vector_store import build_faiss_index, load_index, save_index, search


def fake_embed(texts, model_name):
    vectors = np.zeros((len(texts), EMBEDDING_DIMENSION), dtype="float32")
    for i, text in enumerate(texts):
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        vectors[i, int.from_bytes(digest[:4], "big") % EMBEDDING_DIMENSION] = 1.0
    return vectors


def fake_embed_query(text, model_name):
    return fake_embed([text], model_name)[0]


def write_markdown(path: Path, title: str, source: str, body: str) -> None:
    path.write_text(
        f"# {title}\n\n> Source: {source}\n\n> Crawled: 2026-01-01 00:00:00 UTC\n\n{body}\n",
        encoding="utf-8",
    )


def write_pdf(path: Path, pages: list[str]) -> None:
    document = pymupdf.open()
    for text in pages:
        page = document.new_page()
        page.insert_textbox(pymupdf.Rect(72, 72, 520, 720), text, fontsize=10)
    document.save(str(path))
    document.close()


def write_image_pdf(path: Path, text: str = "") -> None:
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 64, 64), 0)
    pixmap.clear_with(200)
    document = pymupdf.open()
    page = document.new_page()
    if text:
        page.insert_textbox(pymupdf.Rect(72, 72, 520, 200), text, fontsize=10)
    page.insert_image(pymupdf.Rect(72, 240, 240, 400), stream=pixmap.tobytes("png"))
    document.save(str(path))
    document.close()


class RagKnowledgeBaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = Path(tempfile.mkdtemp(prefix="examprep-rag-tests-"))
        self.root = self.temp_dir / "RAG"
        self.website_dir = self.root / "Knowledge_Base" / "IT" / "BE" / "Sem-7" / "Deep Learning" / "Website"
        self.books_dir = self.root / "Knowledge_Base" / "IT" / "BE" / "Sem-7" / "Deep Learning" / "Books"
        self.website_dir.mkdir(parents=True)
        self.books_dir.mkdir(parents=True)
        self.web_resources_dir = self.root / "Knowledge_Base" / "IT" / "BE" / "Sem-7" / "Deep Learning" / "Web_Resources"
        self.vector_root = self.root / "Vector_Store"
        self.assets_root = self.temp_dir / "data" / "rag_assets"
        patches = [
            patch("app.rag.config.KB_ROOT", self.root / "Knowledge_Base"),
            patch("app.rag.config.VECTOR_STORE_ROOT", self.vector_root),
            patch("app.rag.config.RAG_ASSETS_ROOT", self.assets_root),
        ]
        for config_patch in patches:
            config_patch.start()
            self.addCleanup(config_patch.stop)
        self.addCleanup(shutil.rmtree, self.temp_dir, ignore_errors=True)

    def scope(self, subject: str = "Deep Learning") -> SubjectScope:
        return SubjectScope("IT", "BE", "Sem-7", subject)

    def test_markdown_loading_extracts_title_source_and_body(self) -> None:
        path = self.website_dir / "notes.md"
        write_markdown(path, "Deep Learning Basics", "https://example.com/dl", "Neural networks learn representations.")

        text, info = read_markdown_file(path)

        self.assertEqual(info["title"], "Deep Learning Basics")
        self.assertEqual(info["source_url"], "https://example.com/dl")
        self.assertIn("Neural networks learn representations.", text)
        self.assertNotIn("> Source:", text)

    def test_pdf_loading_extracts_page_numbers_and_text(self) -> None:
        path = self.books_dir / "book.pdf"
        write_pdf(path, ["Perceptron and backpropagation are core concepts in deep learning. " * 4,
                         "Convolutional networks use filters, stride, and pooling operations. " * 4])

        pages = read_pdf_pages(path)

        self.assertEqual(len(pages), 2)
        self.assertEqual(pages[0]["page_number"], 1)
        self.assertEqual(pages[1]["page_number"], 2)
        self.assertIn("Perceptron", pages[0]["text"])
        self.assertIn("Convolutional", pages[1]["text"])

    def test_invalid_pdf_is_reported_not_crashed(self) -> None:
        path = self.books_dir / "broken.pdf"
        path.write_bytes(b"not a PDF")

        with self.assertRaises(RuntimeError):
            read_pdf_pages(path)

        metadata, summary = collect_chunks(self.scope(), website_dir=self.website_dir, books_dir=self.books_dir)
        self.assertEqual(metadata, [])
        self.assertTrue(any("broken.pdf" in error for error in summary["errors"]))

    def test_chunking_preserves_overlap_and_handles_empty_text(self) -> None:
        chunks = chunk_text("abcdefghij" * 20, chunk_size=50, overlap=10)

        self.assertGreater(len(chunks), 1)
        self.assertEqual(chunks[0][-10:], chunks[1][:10])
        self.assertEqual(chunk_text("   "), [])
        with self.assertRaises(ValueError):
            chunk_text("some text", chunk_size=10, overlap=10)

    def test_chunking_keeps_sentence_boundaries_when_possible(self) -> None:
        text = " ".join(f"Sentence {index} explains a deep learning concept." for index in range(1, 40))
        chunks = chunk_text(text, chunk_size=120, overlap=12)

        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertLessEqual(len(chunk), 120)
            self.assertTrue(chunk.endswith("."))

    def test_dedupe_key_normalizes_punctuation_and_case(self) -> None:
        self.assertEqual(dedupe_key("Hello,   World!"), dedupe_key("hello world"))

    def test_faiss_index_create_save_load_and_search(self) -> None:
        metadata = [
            {"chunk_id": "c1", "chunk_text": "alpha", "source_url": "https://example.com/a", "subject": "Deep Learning"},
            {"chunk_id": "c2", "chunk_text": "beta", "source_url": "", "subject": "Deep Learning"},
        ]
        index = build_faiss_index(np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype="float32"))
        index_path = self.temp_dir / "index.faiss"
        meta_path = self.temp_dir / "index.meta.json"
        manifest_path = self.temp_dir / "manifest.json"

        save_index(index, metadata, {"scope": "test"}, index_path, meta_path, manifest_path)
        loaded_index, loaded_metadata = load_index(index_path, meta_path)
        results = search(loaded_index, loaded_metadata, np.array([0.9, 0.1, 0.0], dtype="float32"), 1)

        self.assertEqual(loaded_index.d, 3)
        self.assertEqual(loaded_index.ntotal, 2)
        self.assertEqual(len(loaded_metadata), 2)
        self.assertEqual(results[0]["chunk_id"], "c1")
        self.assertEqual(results[0]["source_url"], "https://example.com/a")
        self.assertEqual(json.loads(manifest_path.read_text(encoding="utf-8"))["scope"], "test")

    def test_collect_chunks_is_subject_scoped_and_skips_duplicate_documents(self) -> None:
        body = "Deep learning intro content. " * 10
        write_markdown(self.website_dir / "a.md", "T1", "https://example.com/1", body)
        write_markdown(self.website_dir / "b.md", "T2", "https://example.com/2", "Convolutional networks content. " * 10)
        write_markdown(self.website_dir / "c.md", "T1 Copy", "https://example.com/3", body)
        write_pdf(self.books_dir / "book.pdf", ["Backpropagation chapter text. " * 30])

        metadata, summary = collect_chunks(self.scope("RAG Test Subject"), self.website_dir, self.books_dir)

        self.assertEqual(summary["markdown_files"], 3)
        self.assertEqual(summary["pdf_files"], 1)
        self.assertEqual(summary["duplicate_documents_skipped"], 1)
        self.assertTrue(metadata)
        for item in metadata:
            self.assertEqual(item["department"], "IT")
            self.assertEqual(item["degree"], "BE")
            self.assertEqual(item["semester"], "Sem-7")
            self.assertEqual(item["subject"], "RAG Test Subject")
            for key in ("chunk_id", "chunk_text", "source_type", "source_filename", "source_path", "source_url", "page_number", "topic"):
                self.assertIn(key, item)

    def test_web_resources_are_indexed_and_inventory_is_written(self) -> None:
        self.web_resources_dir.mkdir(parents=True)
        write_markdown(self.web_resources_dir / "curated.md", "Curated Notes", "https://example.com/curated", "Curated deep learning notes. " * 10)
        write_pdf(self.books_dir / "book.pdf", ["Book deep learning content. " * 10])

        result = build_sources_inventory(self.scope())
        metadata, summary = collect_chunks(self.scope())
        payload = json.loads(self.scope().sources_json_path.read_text(encoding="utf-8"))

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["totals"]["web_resource_files"], 1)
        self.assertTrue(any(item["source_type"] == "web_resource" for item in metadata))
        self.assertEqual(payload["totals"]["pdf_files"], 1)
        self.assertEqual(payload["source_count"], 2)
        self.assertTrue(any(source["source_type"] == "book" for source in payload["sources"]))
        self.assertTrue(summary["sources"])

    def test_image_pdf_extracts_assets_and_flags_missing_ocr(self) -> None:
        write_image_pdf(self.books_dir / "scanned.pdf")

        with patch("app.rag.loader._ocr_available", return_value=(False, ["pytesseract", "PIL", "tesseract-binary"])):
            metadata, summary = collect_chunks(self.scope(), ocr_mode="auto")
        book = next(source for source in summary["sources"] if source["source_filename"] == "scanned.pdf")

        self.assertEqual(metadata, [])
        self.assertEqual(book["status"], "ocr_unresolved")
        self.assertEqual(book["pages_needing_ocr"], 1)
        self.assertGreaterEqual(book["images_saved"], 1)
        self.assertTrue(book["ocr_missing"])

    def test_build_index_metadata_alignment_and_rebuild_safety(self) -> None:
        write_markdown(self.website_dir / "a.md", "T1", "https://example.com/1", "Deep learning intro content. " * 10)

        first = build_subject_index(self.scope(), website_dir=self.website_dir, books_dir=self.books_dir, embed_texts_fn=fake_embed)
        index, metadata = load_index(self.scope().index_path, self.scope().meta_path)
        manifest = json.loads(self.scope().manifest_path.read_text(encoding="utf-8"))

        self.assertEqual(first["status"], "completed")
        self.assertEqual(index.ntotal, len(metadata))
        self.assertEqual(manifest["chunk_count"], len(metadata))
        self.assertEqual(manifest["scope"]["subject"], "Deep Learning")

        skipped = build_subject_index(self.scope(), website_dir=self.website_dir, books_dir=self.books_dir, embed_texts_fn=fake_embed)
        self.assertEqual(skipped["status"], "skipped")

        rebuilt = build_subject_index(self.scope(), overwrite=True, website_dir=self.website_dir, books_dir=self.books_dir, embed_texts_fn=fake_embed)
        backups = list(self.scope().vector_dir.glob("*.bak"))
        self.assertEqual(rebuilt["status"], "completed")
        self.assertTrue(backups)

    def test_build_rejects_wrong_embedding_dimensions(self) -> None:
        write_markdown(self.website_dir / "a.md", "T1", "https://example.com/1", "Deep learning intro content. " * 10)

        def wrong_embed(texts, model_name):
            return np.zeros((len(texts), 8), dtype="float32")

        with self.assertRaises(ValueError):
            build_subject_index(self.scope(), website_dir=self.website_dir, books_dir=self.books_dir, embed_texts_fn=wrong_embed)

    def test_retrieval_missing_index_and_empty_query(self) -> None:
        missing = retrieve(self.scope(), "backpropagation", embed_query_fn=fake_embed_query)
        empty = retrieve(self.scope(), "   ", embed_query_fn=fake_embed_query)

        self.assertEqual(missing["status"], "index_missing")
        self.assertEqual(missing["results"], [])
        self.assertEqual(empty["status"], "empty_query")

    def test_empty_source_directories_return_empty_index_status(self) -> None:
        result = build_subject_index(self.scope(), website_dir=self.website_dir, books_dir=self.books_dir, embed_texts_fn=fake_embed)

        self.assertEqual(result["status"], "empty")
        self.assertFalse(self.scope().index_path.exists())

    def test_retrieval_returns_subject_scoped_chunks_with_source_metadata(self) -> None:
        write_markdown(self.website_dir / "a.md", "T1", "https://example.com/1", "Deep learning intro content. " * 10)
        build_subject_index(self.scope(), website_dir=self.website_dir, books_dir=self.books_dir, embed_texts_fn=fake_embed)

        result = retrieve(self.scope(), "deep learning", top_k=3, embed_query_fn=fake_embed_query)

        self.assertEqual(result["status"], "ok")
        self.assertTrue(result["results"])
        for item in result["results"]:
            self.assertEqual(item["department"], "IT")
            self.assertEqual(item["subject"], "Deep Learning")
            self.assertIn("source_filename", item)
            self.assertIn("source_url", item)
            self.assertIn("chunk_text", item)

    def test_crawler_parsing_and_url_normalization(self) -> None:
        html = """
        <html><head><title>Deep Learning Page</title></head><body>
          <nav>Navigation should be removed</nav>
          <main>
            <h1>Deep Learning</h1>
            <p>Neural networks learn representations from data.</p>
            <ul><li>Backpropagation</li></ul>
          </main>
          <a href="/next">Next</a>
        </body></html>
        """
        title, content, links = extract_page(html, "https://example.com/course/page")

        self.assertEqual(title, "Deep Learning Page")
        self.assertIn("# Deep Learning", content)
        self.assertIn("Neural networks", content)
        self.assertNotIn("Navigation should be removed", content)
        self.assertIn("https://example.com/next", links)
        self.assertEqual(normalize_url("HTTPS://Example.com//a//b/?x=1#frag"), "https://example.com/a/b?x=1")
        self.assertEqual(slugify("Deep Learning: Unit 1"), "deep-learning-unit-1")
        prefixes = seed_path_prefixes(["https://example.com/course/page"])
        self.assertTrue(path_allowed("https://example.com/course/unit-1", prefixes))
        self.assertFalse(path_allowed("https://example.com/other/page", prefixes))

    def test_crawler_saves_markdown_and_skips_duplicate_rerun(self) -> None:
        html = """
        <html><head><title>Deep Learning Page</title></head><body>
          <main><h1>Deep Learning</h1><p>""" + ("Neural networks learn representations from data. " * 10) + """</p></main>
        </body></html>
        """

        class FakeResponse:
            status_code = 200
            headers = {"content-type": "text/html; charset=utf-8"}
            url = "https://example.com/page"
            text = html

        class FakeSession:
            def __init__(self):
                self.headers = {}

            def get(self, url, timeout=None, allow_redirects=True):
                return FakeResponse()

        site = self.website_dir
        session = FakeSession()
        with patch("app.rag.crawler.ensure_scope_dirs"), \
             patch.object(SubjectScope, "website_dir", new=property(lambda self: site)), \
             patch("app.rag.crawler.allowed_by_robots", return_value=True), \
             patch("app.rag.crawler.requests.Session", return_value=session):
            first = crawl_urls(
                ["https://example.com/page"],
                scope=self.scope(),
                max_pages=1,
                max_depth=0,
                delay_seconds=0,
                overwrite=False,
            )
            second = crawl_urls(
                ["https://example.com/page"],
                scope=self.scope(),
                max_pages=1,
                max_depth=0,
                delay_seconds=0,
                overwrite=False,
            )

        self.assertEqual(first["saved_count"], 1)
        self.assertEqual(second["saved_count"], 0)
        self.assertTrue(any(item["reason"] == "duplicate_content" for item in second["skipped"]))
        self.assertEqual(len(list(self.website_dir.glob("*.md"))), 1)


if __name__ == "__main__":
    unittest.main()
