import uuid
from typing import Any

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import TimestampMixin, uuid_pk


class Skill(Base):
    __tablename__ = "skills"

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    slug: Mapped[str] = mapped_column(String(90), unique=True, nullable=False)


class CandidateSkill(Base):
    __tablename__ = "candidate_skills"

    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("candidate_profiles.id", ondelete="CASCADE"),
        primary_key=True,
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True,
        index=True,
    )
    skill: Mapped[Skill] = relationship(lazy="joined")


class CandidateProfile(TimestampMixin, Base):
    __tablename__ = "candidate_profiles"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True,
        nullable=False,
    )
    headline: Mapped[str | None] = mapped_column(String(200))
    photo_key: Mapped[str | None] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(40))
    country: Mapped[str | None] = mapped_column(String(2))
    city: Mapped[str | None] = mapped_column(String(120))
    current_title: Mapped[str | None] = mapped_column(String(160))
    years_experience: Mapped[int | None] = mapped_column(Integer)
    summary: Mapped[str | None] = mapped_column(Text)
    experience: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    education: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    certifications: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, nullable=False
    )
    portfolio_url: Mapped[str | None] = mapped_column(String(500))
    linkedin_url: Mapped[str | None] = mapped_column(String(500))
    github_url: Mapped[str | None] = mapped_column(String(500))
    preferred_titles: Mapped[list[str]] = mapped_column(ARRAY(String(160)), default=list,
                                                        nullable=False)
    preferred_industries: Mapped[list[str]] = mapped_column(ARRAY(String(120)), default=list,
                                                            nullable=False)
    preferred_countries: Mapped[list[str]] = mapped_column(ARRAY(String(2)), default=list,
                                                           nullable=False)
    preferred_salary_min: Mapped[int | None] = mapped_column(Integer)
    preferred_salary_currency: Mapped[str | None] = mapped_column(String(3))
    preferred_salary_period: Mapped[str | None] = mapped_column(String(10))
    employment_types: Mapped[list[str]] = mapped_column(ARRAY(String(20)), default=list,
                                                        nullable=False)
    workplace_types: Mapped[list[str]] = mapped_column(ARRAY(String(10)), default=list,
                                                       nullable=False)
    availability: Mapped[str | None] = mapped_column(String(40))
    resume_file_key: Mapped[str | None] = mapped_column(String(100))

    skills: Mapped[list[CandidateSkill]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )
