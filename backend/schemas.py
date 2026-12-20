
from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
    validator,
)


class UserRegister(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=150)
    password: str = Field(min_length=8, max_length=72)

    @validator("email")
    def validate_email(cls, value):
        value = value.strip().lower()

        if "@" not in value or "." not in value.split("@")[-1]:
            raise ValueError("Enter a valid email address")

        return value

    @validator("password")
    def validate_password_bytes(cls, value):
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 UTF-8 bytes")

        return value


class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    message: str


class CurrentUserResponse(BaseModel):
    id: int
    name: str
    email: str


class UserLogin(BaseModel):
    email: str
    password: str = Field(min_length=1, max_length=72)


class AdminLogin(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=72)


class PredictionRequest(BaseModel):
    title: str = Field(default="", max_length=500)
    company_profile: str = Field(default="", max_length=50000)
    description: str = Field(default="", max_length=100000)
    requirements: str = Field(default="", max_length=50000)

    @model_validator(mode="after")
    def require_posting_text(self):
        if not any(
            value.strip()
            for value in (
                self.title,
                self.company_profile,
                self.description,
                self.requirements,
            )
        ):
            raise ValueError("At least one job-posting field must contain text")
        return self


class PredictionResponse(BaseModel):
    is_fraudulent: bool
    fraud_probability: float = Field(ge=0.0, le=1.0)
    threshold: float = Field(ge=0.0, le=1.0)


class JobCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    company: str = Field(min_length=2, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    salary: str | None = Field(default=None, max_length=100)
    description: str = Field(min_length=10, max_length=100000)
    company_profile: str = Field(default="", max_length=50000)
    requirements: str = Field(default="", max_length=50000)
    company_website: HttpUrl
    apply_link: HttpUrl

    @field_validator("company_website", "apply_link")
    @classmethod
    def require_http_url(cls, value):
        if value.scheme not in {"http", "https"}:
            raise ValueError("URL must use http or https")
        if len(str(value)) > 500:
            raise ValueError("URL must not exceed 500 characters")
        return value


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    company: str
    location: str | None
    salary: str | None
    description: str
    company_profile: str | None
    requirements: str | None
    company_website: str | None
    company_domain: str | None
    apply_link: str | None
    is_genuine: bool | None
    fraud_probability: float | None
    is_approved: bool
    status: Literal["pending", "approved", "rejected"]
    review_note: str | None
    reviewed_at: datetime | None
    employer_verification_status: Literal["pending", "verified", "rejected"]
    employer_verification_note: str | None
    employer_verified_at: datetime | None
    employer_verified_by_admin_id: int | None
    created_at: datetime | None


class UserJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    company: str
    location: str | None
    salary: str | None
    description: str
    company_profile: str | None
    requirements: str | None
    company_website: str | None
    company_domain: str | None
    apply_link: str | None
    is_genuine: bool | None
    fraud_probability: float | None
    is_approved: bool
    status: Literal["pending", "approved", "rejected"]
    review_note: str | None
    reviewed_at: datetime | None
    employer_verification_status: Literal["pending", "verified", "rejected"]
    created_at: datetime | None


class PublicJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    company: str
    location: str | None
    salary: str | None
    description: str
    company_profile: str | None
    requirements: str | None
    company_website: str | None
    company_domain: str | None
    employer_verification_status: Literal["pending", "verified", "rejected"]
    apply_link: str | None
    created_at: datetime | None


class EmployerVerification(BaseModel):
    status: Literal["pending", "verified", "rejected"]
    evidence_note: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def require_evidence_for_decision(self):
        if self.status in {"verified", "rejected"} and not (
            self.evidence_note and self.evidence_note.strip()
        ):
            raise ValueError("An evidence note is required for verification decisions")
        return self


class JobReview(BaseModel):
    status: Literal["approved", "rejected"]
    review_note: str | None = Field(default=None, max_length=1000)
