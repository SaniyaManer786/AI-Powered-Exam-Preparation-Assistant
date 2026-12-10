import re

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

EMAIL_PATTERN = re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')


def _validate_password_bytes(value: str) -> str:
    if len(value.encode('utf-8')) > 72:
        raise ValueError('Password must be at most 72 bytes.')
    return value


class SignupRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=6, max_length=128)
    confirm_password: str = Field(
        alias='confirmPassword',
        min_length=6,
        max_length=128,
    )

    @field_validator('name')
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError('Full name is required.')
        return normalized

    @field_validator('email')
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not EMAIL_PATTERN.fullmatch(normalized):
            raise ValueError('Enter a valid email ID.')
        return normalized

    @field_validator('password', 'confirm_password')
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_password_bytes(value)

    @model_validator(mode='after')
    def passwords_match(self) -> 'SignupRequest':
        if self.password != self.confirm_password:
            raise ValueError('Passwords do not match.')
        return self


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=6, max_length=128)
    remember: bool = False

    @field_validator('email')
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not EMAIL_PATTERN.fullmatch(normalized):
            raise ValueError('Enter a valid email ID.')
        return normalized

    @field_validator('password')
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_password_bytes(value)


class UserResponse(BaseModel):
    id: int
    name: str
    email: str


class AuthResponse(BaseModel):
    user: UserResponse
    message: str


class MessageResponse(BaseModel):
    message: str
