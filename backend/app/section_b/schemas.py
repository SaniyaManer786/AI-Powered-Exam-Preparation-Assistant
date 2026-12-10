from pydantic import BaseModel, Field


class SectionBRequest(BaseModel):
    branchId: str = Field(min_length=1)
    year: str = Field(min_length=1)
    pattern: str = Field(min_length=1)
    semester: str = Field(min_length=1)
    subject: str = Field(min_length=1)
    force: bool = False


class SectionBQuestion(BaseModel):
    id: int
    unitNumber: str
    topicName: str
    text: str
    marks: int
    originalMarks: int | None = None
    effectiveMarks: int = 0
    marksSource: str = ''
    isDefaultMarks: bool = False
    priority: str
    source: str
    model: str
    groupKey: str


class SectionBSummary(BaseModel):
    unitCount: int
    questionCount: int
    model: str
    generatedAt: str | None = None


class SectionBResult(BaseModel):
    status: str
    branchId: str
    year: str
    pattern: str
    semester: str
    subject: str
    summary: SectionBSummary
    questions: list[SectionBQuestion]


class SectionBStatus(BaseModel):
    status: str
    stage: str = ''
    model: str = ''
    unitCount: int = 0
    questionCount: int = 0
    error: str = ''
    generatedAt: str | None = None
