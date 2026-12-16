from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.job import JobCard


class FactorOut(BaseModel):
    name: str
    weight: int
    score: float
    detail: dict


class MatchOut(BaseModel):
    available: Literal[True] = True
    percent: int
    factors: list[FactorOut]
    matching_skills: list[str]
    missing_skills: list[str]
    note: str


class MatchUnavailable(BaseModel):
    available: Literal[False] = False
    hint: Literal["add_skills_title"] = "add_skills_title"


class MatchesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slugs: list[str] = Field(max_length=50)


class RecommendedCard(JobCard):
    match_percent: int


class RecommendedPage(BaseModel):
    items: list[RecommendedCard]
    total: int
    page: int
    page_size: int
