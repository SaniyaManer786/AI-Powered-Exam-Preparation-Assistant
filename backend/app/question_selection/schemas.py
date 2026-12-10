from pydantic import BaseModel, Field


class SaveSelectionRequest(BaseModel):
    branchId: str = Field(min_length=1)
    year: str = Field(min_length=1)
    pattern: str = Field(min_length=1)
    semester: str = Field(min_length=1)
    subject: str = Field(min_length=1)
    questionIds: list[str] = Field(default_factory=list, max_length=500)


class SelectionQuestion(BaseModel):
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


class SelectionResult(BaseModel):
    branchId: str
    year: str
    pattern: str
    semester: str
    subject: str
    questionIds: list[str]
    questions: list[SelectionQuestion]
