import uuid
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.core.locales import SUPPORTED_LOCALES
from app.core.security import MAX_PASSWORD_LENGTH, validate_password_strength

SelfServiceRole = Literal["candidate", "employer"]


def _normalise_email(value: str) -> str:
    return value.strip().lower()


class EmailIn(BaseModel):
    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def _norm(cls, v: str) -> str:
        return _normalise_email(v) if isinstance(v, str) else v


class RegisterIn(EmailIn):
    password: str = Field(max_length=MAX_PASSWORD_LENGTH)
    full_name: str = Field(min_length=1, max_length=160)
    role: SelfServiceRole
    locale: str = "en"

    @field_validator("full_name")
    @classmethod
    def _strip_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Name is required.")
        return v

    @field_validator("locale")
    @classmethod
    def _locale(cls, v: str) -> str:
        if v not in SUPPORTED_LOCALES:
            raise ValueError("Unsupported locale.")
        return v

    @model_validator(mode="after")
    def _strength(self) -> "RegisterIn":
        validate_password_strength(self.password, email=self.email)
        return self


class LoginIn(EmailIn):
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class TokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class ResetPasswordIn(TokenIn):
    password: str = Field(max_length=MAX_PASSWORD_LENGTH)

    @field_validator("password")
    @classmethod
    def _strength(cls, v: str) -> str:
        validate_password_strength(v)
        return v


class PasswordConfirmIn(BaseModel):
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class MeOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    roles: list[str]
    email_verified: bool
    preferred_locale: str
    onboarding_complete: bool


class AddRoleIn(BaseModel):
    role: SelfServiceRole


class MePatchIn(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=160)
    preferred_locale: str | None = None

    @field_validator("full_name")
    @classmethod
    def _name(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = " ".join(v.split())
        if not v:
            raise ValueError("Name is required.")
        return v

    @field_validator("preferred_locale")
    @classmethod
    def _locale(cls, v: str | None) -> str | None:
        if v is not None and v not in SUPPORTED_LOCALES:
            raise ValueError("Unsupported locale.")
        return v
