from pydantic import BaseModel, Field


class PyqAnalysisRequest(BaseModel):
    branchId: str = Field(min_length=1)
    year: str = Field(min_length=1)
    pattern: str = Field(min_length=1)
    semester: str = Field(min_length=1)
    subject: str = Field(min_length=1)


class PyqAnalysisSummary(BaseModel):
    candidatePapers: int
    eligiblePapers: int
    successfullyAnalysed: int
    successfullyAnalysedPapers: int
    partiallyAnalysed: int
    partiallyAnalysedPapers: int
    failedPapers: int
    ocrRequiredPapers: int
    totalQuestions: int
    groupCount: int
    similarityThreshold: float


class PyqQuestionVariation(BaseModel):
    id: int
    text: str
    questionNumber: str
    marks: int
    pageNumber: int
    uncertain: bool
    warning: str
    paperLabel: str
    fileName: str
    relativePath: str
    documentId: int


class PyqSourceReference(BaseModel):
    documentId: int
    paperLabel: str
    fileName: str
    relativePath: str
    pageNumber: int
    questionNumber: str


class PyqAnalysisGroup(BaseModel):
    id: int
    representativeQuestion: str
    normalizedQuestion: str
    frequency: float
    paperCount: int
    priority: str
    marks: int
    questionNumber: str
    pageNumber: int
    variations: list[PyqQuestionVariation]
    sources: list[PyqSourceReference]


class PyqAnalysisResult(BaseModel):
    branchId: str
    year: str
    pattern: str
    semester: str
    subject: str
    summary: PyqAnalysisSummary
    groups: list[PyqAnalysisGroup]


class PyqAnalysisStatus(BaseModel):
    status: str
    summary: PyqAnalysisSummary | None = None
