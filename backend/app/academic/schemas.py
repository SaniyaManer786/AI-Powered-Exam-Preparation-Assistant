from pydantic import BaseModel, ConfigDict, Field


class AcademicProfileBase(BaseModel):
    model_config = ConfigDict(populate_by_name=True, str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    branch_id: str = Field(alias='branchId', min_length=1, max_length=100)
    branch_label: str = Field(alias='branchLabel', default='', max_length=150)
    year: str = Field(min_length=1, max_length=20)
    pattern: str = Field(min_length=1, max_length=50)
    semester: str = Field(min_length=1, max_length=30)
    subject: str = Field(min_length=1, max_length=200)


class AcademicProfileResponse(AcademicProfileBase):
    id: int
    created_at: str = Field(alias='createdAt')
    updated_at: str = Field(alias='updatedAt')
