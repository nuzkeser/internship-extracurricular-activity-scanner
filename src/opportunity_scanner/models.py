"""Pydantic data models for Opportunity Scanner."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

OpportunityKind = Literal[
    "internship",
    "hackathon",
    "fellowship",
    "research",
    "competition",
    "volunteering",
    "open_source",
    "scholarship",
    "conference",
    "extracurricular",
]

FilterKind = Literal[
    "all",
    "internship",
    "extracurricular",
    "hackathon",
    "fellowship",
    "research",
    "competition",
    "volunteering",
    "open_source",
    "scholarship",
    "conference",
]

EducationLevel = Literal[
    "any",
    "high_school",
    "undergraduate",
    "masters",
    "phd",
]

EXTRACURRICULAR_KINDS: set[str] = {
    "hackathon",
    "fellowship",
    "research",
    "competition",
    "volunteering",
    "open_source",
    "scholarship",
    "conference",
    "extracurricular",
}


class CandidateProfile(BaseModel):
    """Structured candidate profile extracted from a CV/resume."""

    source_file: str | None = None
    name: str | None = None
    email: str | None = None
    education_level: Literal["high_school", "undergraduate", "masters", "phd", "unknown"] = "unknown"
    majors: list[str] = Field(default_factory=list)
    graduation_year: int | None = None
    experience_level: Literal["student", "early_career", "experienced"] = "student"
    skills: list[str] = Field(default_factory=list)
    skills_by_category: dict[str, list[str]] = Field(default_factory=dict)
    domains: list[str] = Field(default_factory=list)
    spoken_languages: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    prior_activities: list[str] = Field(default_factory=list)
    suggested_queries: list[str] = Field(default_factory=list)
    raw_char_count: int = 0
    summary: str = ""


class SearchFilters(BaseModel):
    """Normalized filter set for searching internships and extracurriculars."""

    query: str | None = None
    kind: FilterKind = "all"
    skills: list[str] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)
    location: str | None = None
    remote_only: bool = False
    education_level: EducationLevel = "any"
    paid_only: bool = False
    requires_sponsorship: bool = False
    sources: list[str] = Field(default_factory=list)
    custom_rss_urls: list[str] = Field(default_factory=list)
    limit: int = Field(default=25, ge=1, le=100)
    bypass_cache: bool = False


class Opportunity(BaseModel):
    """Normalized representation of an internship or extracurricular opportunity."""

    id: str
    title: str
    organization: str
    kind: OpportunityKind
    source: str
    url: str
    description: str = ""
    locations: list[str] = Field(default_factory=list)
    remote: bool = False
    tags: list[str] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)
    education_levels: list[str] = Field(default_factory=list)
    paid: bool | None = None
    sponsorship: str | None = None
    posted_at: str | None = None
    deadline: str | None = None
    term: str | None = None
    raw_metadata: dict[str, object] = Field(default_factory=dict)


class ScoredOpportunity(BaseModel):
    """An opportunity scored and annotated against a CV and/or filters."""

    opportunity: Opportunity
    score: float = Field(ge=0.0, le=100.0)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    matched_domains: list[str] = Field(default_factory=list)
    match_reasons: list[str] = Field(default_factory=list)
    eligibility_notes: list[str] = Field(default_factory=list)


class SourceStatus(BaseModel):
    """Per-source execution status returned with every search."""

    source: str
    ok: bool
    fetched_count: int = 0
    from_cache: bool = False
    error: str | None = None


class SearchResponse(BaseModel):
    """Complete search output returned by MCP tools."""

    filters_applied: SearchFilters
    profile: CandidateProfile | None = None
    total_candidates_scanned: int = 0
    total_matched: int = 0
    results: list[ScoredOpportunity] = Field(default_factory=list)
    source_statuses: list[SourceStatus] = Field(default_factory=list)


class TrackedOpportunity(BaseModel):
    """Saved opportunity inside the local application tracker."""

    id: str
    title: str
    organization: str
    kind: str
    url: str
    source: str = "manual"
    status: Literal["saved", "interested", "preparing", "applied", "interviewing", "accepted", "rejected"] = "saved"
    deadline: str | None = None
    location: str | None = None
    match_score: float | None = None
    notes: str = ""
    tags: list[str] = Field(default_factory=list)
    saved_at: str = ""
    updated_at: str = ""
