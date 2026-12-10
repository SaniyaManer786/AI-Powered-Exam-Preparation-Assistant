from pydantic import BaseModel, Field


class AnswerGenerationRequest(BaseModel):
    branchId: str = Field(min_length=1)
    year: str = Field(min_length=1)
    pattern: str = Field(min_length=1)
    semester: str = Field(min_length=1)
    subject: str = Field(min_length=1)
    questionIds: list[str] = Field(min_length=1, max_length=50)
    force: bool = False


class AnswerSection(BaseModel):
    heading: str
    points: list[str]


class AnswerDiagram(BaseModel):
    type: str = 'mermaid'
    title: str = ''
    code: str


class AnswerContent(BaseModel):
    intro: str
    sections: list[AnswerSection]
    diagram: AnswerDiagram | None = None
    insufficientContext: bool = False


class AnswerSourceImage(BaseModel):
    assetPath: str
    pageNumber: int | None = None
    width: int | None = None
    height: int | None = None
    nearbyText: str = ''


class AnswerSource(BaseModel):
    chunkId: str
    sourceType: str
    sourceFilename: str
    sourcePath: str
    topic: str
    pageNumber: int | None = None
    snippet: str
    similarity: float
    used: bool = False
    imageAssets: list[AnswerSourceImage] = Field(default_factory=list)


class AnswerQuestion(BaseModel):
    id: str
    section: str
    sourceQuestionId: int
    text: str
    marks: int
    originalMarks: int | None = None
    effectiveMarks: int = 0
    marksSource: str = ''
    isDefaultMarks: bool = False
    priority: str = ''
    unitNumber: str = ''
    topicName: str = ''


class AnswerQuestionList(BaseModel):
    branchId: str
    year: str
    pattern: str
    semester: str
    subject: str
    questions: list[AnswerQuestion]


class AnswerGenerationStatus(BaseModel):
    status: str
    stage: str = ''
    model: str = ''
    selectedCount: int = 0
    completedCount: int = 0
    failedCount: int = 0
    error: str = ''
    generatedAt: str | None = None


class AnswerGenerationSummary(BaseModel):
    selectedCount: int
    completedCount: int
    failedCount: int
    model: str
    generatedAt: str | None = None


class AnswerGenerationItem(BaseModel):
    id: int
    questionId: str
    section: str
    sourceQuestionId: int
    questionText: str
    marks: int
    originalMarks: int | None = None
    effectiveMarks: int = 0
    marksSource: str = ''
    isDefaultMarks: bool = False
    status: str
    error: str = ''
    edited: bool = False
    answer: AnswerContent | None = None
    sources: list[AnswerSource] = Field(default_factory=list)
    model: str = ''
    provider: str = ''
    generatedAt: str | None = None
    updatedAt: str


class AnswerGenerationResult(BaseModel):
    status: str
    branchId: str
    year: str
    pattern: str
    semester: str
    subject: str
    summary: AnswerGenerationSummary
    answers: list[AnswerGenerationItem]


class AnswerUpdateRequest(BaseModel):
    answer: AnswerContent
