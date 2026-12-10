"""Subject-scoped RAG utilities for ExamPrep AI.

Manual use only. No startup indexing/crawling.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.config import ROOT_DIR


RAG_ROOT = ROOT_DIR / "RAG"
KB_ROOT = RAG_ROOT / "Knowledge_Base"
VECTOR_STORE_ROOT = RAG_ROOT / "Vector_Store"
DATA_ROOT = ROOT_DIR / "data"
RAG_ASSETS_ROOT = DATA_ROOT / "rag_assets"

DEFAULT_DEPARTMENT = "IT"
DEFAULT_DEGREE = "BE"
DEFAULT_SEMESTER = "Sem-7"
DEFAULT_SUBJECT = "Deep Learning"

EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
EMBEDDING_DIMENSION = 384
EMBEDDING_BATCH_SIZE = 32
CHUNK_SIZE = 600
CHUNK_OVERLAP = 60
TOP_K_DEFAULT = 5
OCR_PAGE_MIN_CHARS = 80
OCR_LANG = "eng"
OCR_DPI = 200


@dataclass(frozen=True)
class SubjectScope:
    department: str = DEFAULT_DEPARTMENT
    degree: str = DEFAULT_DEGREE
    semester: str = DEFAULT_SEMESTER
    subject: str = DEFAULT_SUBJECT

    @property
    def kb_dir(self) -> Path:
        return KB_ROOT / self.department / self.degree / self.semester / self.subject

    @property
    def website_dir(self) -> Path:
        return self.kb_dir / "Website"

    @property
    def web_resources_dir(self) -> Path:
        return self.kb_dir / "Web_Resources"

    @property
    def books_dir(self) -> Path:
        return self.kb_dir / "Books"

    @property
    def sources_json_path(self) -> Path:
        return self.kb_dir / "sources.json"

    @property
    def vector_dir(self) -> Path:
        return VECTOR_STORE_ROOT / self.department / self.degree / self.semester / self.subject

    @property
    def assets_dir(self) -> Path:
        return RAG_ASSETS_ROOT / self.department / self.degree / self.semester / self.subject

    @property
    def index_path(self) -> Path:
        return self.vector_dir / "index.faiss"

    @property
    def meta_path(self) -> Path:
        return self.vector_dir / "index.meta.json"

    @property
    def manifest_path(self) -> Path:
        return self.vector_dir / "manifest.json"

    def as_dict(self) -> dict[str, str]:
        return {
            "department": self.department,
            "degree": self.degree,
            "semester": self.semester,
            "subject": self.subject,
        }


def ensure_scope_dirs(scope: SubjectScope) -> None:
    # Website/Books are pre-created for initial scope; do not recreate/rename/delete.
    scope.web_resources_dir.mkdir(parents=True, exist_ok=True)
    scope.assets_dir.mkdir(parents=True, exist_ok=True)
    scope.vector_dir.mkdir(parents=True, exist_ok=True)


def relative_to_root(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT_DIR.resolve())).replace("\\", "/")
    except ValueError:
        return str(path.resolve()).replace("\\", "/")
