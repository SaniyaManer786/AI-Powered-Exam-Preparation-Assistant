from pydantic import BaseModel, Field


class IngestionSummary(BaseModel):
    discovered: int
    ingested: int
    updated: int
    skipped: int
    failed: int
    requires_ocr: int
    unique_papers: int = 0
    duplicate_copies: int = 0
    extracted: int = 0
    partial: int = 0
    unresolved_metadata: int = 0
    pattern_missing: int = 0
    missing_source: int = 0


class IngestionRunResponse(BaseModel):
    syllabus: IngestionSummary | None = None
    pyq: IngestionSummary | None = None


class CatalogBranch(BaseModel):
    id: str
    label: str


class CatalogSubject(BaseModel):
    name: str
    papers: int = 0
    semesters: list[str] = Field(default_factory=list)
    courseCode: str = ''
    source: str = 'syllabus'
    hasSyllabus: bool = True
    sourceSubject: str = ''


class PyqDocument(BaseModel):
    id: int
    fileName: str
    relativePath: str
    paperLabel: str
    sourceSubject: str
    fileHash: str
    pageCount: int = 0
    textCharCount: int = 0
    extractionStatus: str
    requiresOcr: bool = False


class InCatalogReconciliation(BaseModel):
    rows: int
    uniquePapers: int
    matchedRows: int
    matchedUniquePapers: int
    pyqOnlyRows: int
    pyqOnlyUniquePapers: int
    pyqOnlySubjectCount: int
    groupCount: int


class OutsideCatalogReconciliation(BaseModel):
    rows: int
    uniquePapers: int
    groupCount: int


class CatalogReconciliation(BaseModel):
    sourcePyqPdfs: int
    uniquePyqPapers: int
    duplicateCopies: int
    catalogGroupCount: int
    inCatalog: InCatalogReconciliation
    outsideCatalog: OutsideCatalogReconciliation


class IngestionStatusResponse(BaseModel):
    syllabus: IngestionSummary
    pyq: IngestionSummary
    syllabusAvailable: bool
    pyqAvailable: bool
    lastIngestedAt: str | None = None