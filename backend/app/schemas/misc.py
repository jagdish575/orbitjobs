from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.locales import SUPPORTED_LOCALES


class NewsletterIn(BaseModel):
    email: EmailStr
    locale: str = "en"

    @field_validator("email", mode="before")
    @classmethod
    def _norm(cls, v: str) -> str:
        return v.strip().lower() if isinstance(v, str) else v

    @field_validator("locale")
    @classmethod
    def _locale(cls, v: str) -> str:
        if v not in SUPPORTED_LOCALES:
            raise ValueError("Unsupported locale.")
        return v


class ContactIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    email: EmailStr
    subject: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1, max_length=5000)
    website: str | None = Field(default=None, max_length=500)  # honeypot: humans leave it empty
