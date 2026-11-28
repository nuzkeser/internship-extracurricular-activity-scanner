"""FastMCP server exposing CV parsing, multi-source opportunity scanning, matching, and tracking tools."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .cache import TTLCache
from .cv_parser import parse_cv
from .matcher import filter_and_score_opportunities
from .models import CandidateProfile, SearchFilters, SearchResponse
from .sources import build_default_registry, fetch_from_sources, list_source_metadata
from .sources.base import HttpFetcher
from .sources.curated_programs import DATA_FILE as CURATED_PROGRAMS_FILE
from .tracker import OpportunityTracker


# ---------------------------------------------------------------------------
# Pure service functions (callable directly in tests or wrapped by FastMCP)
# ---------------------------------------------------------------------------


def svc_parse_cv(cv_path: str | None = None, cv_text: str | None = None) -> dict[str, Any]:
    """Parse a PDF, DOCX, TXT, or Markdown CV (or raw text) into a structured candidate profile."""
    profile = parse_cv(cv_path=cv_path, cv_text=cv_text)
    return profile.model_dump()


def svc_list_sources() -> dict[str, Any]:
    """List all free public opportunity sources (no API keys required)."""
    sources = [asdict(meta) for meta in list_source_metadata()]
    return {"total": len(sources), "sources": sources}


async def svc_search_opportunities(
    query: str | None = None,
    kind: str = "all",
    skills: list[str] | None = None,
    domains: list[str] | None = None,
    location: str | None = None,
    remote_only: bool = False,
    education_level: str = "any",
    paid_only: bool = False,
    requires_sponsorship: bool = False,
    sources: list[str] | None = None,
    custom_rss_urls: list[str] | None = None,
    limit: int = 25,
    bypass_cache: bool = False,
    *,
    registry: dict[str, Any] | None = None,
    fetcher: HttpFetcher | None = None,
    cache: TTLCache | None = None,
) -> dict[str, Any]:
    """Search internships and extracurricular activities across free public APIs and feeds."""
    filters = SearchFilters(
        query=query,
        kind=kind,  # type: ignore[arg-type]
        skills=skills or [],
        domains=domains or [],
        location=location,
        remote_only=remote_only,
        education_level=education_level,  # type: ignore[arg-type]
        paid_only=paid_only,
        requires_sponsorship=requires_sponsorship,
        sources=sources or [],
        custom_rss_urls=custom_rss_urls or [],
        limit=max(1, min(limit, 100)),
        bypass_cache=bypass_cache,
    )
    raw_opps, statuses = await fetch_from_sources(
        filters=filters,
        registry=registry,
        fetcher=fetcher,
        cache=cache,
    )
    scored = filter_and_score_opportunities(raw_opps, filters=filters, profile=None)
    response = SearchResponse(
        filters_applied=filters,
        profile=None,
        total_candidates_scanned=len(raw_opps),
        total_matched=len(scored),
        results=scored[: filters.limit],
        source_statuses=statuses,
    )
    return response.model_dump()


async def svc_match_opportunities_to_cv(
    cv_path: str | None = None,
    cv_text: str | None = None,
    query: str | None = None,
    kind: str = "all",
    extra_skills: list[str] | None = None,
    domains: list[str] | None = None,
    location: str | None = None,
    remote_only: bool = False,
    education_level: str | None = None,
    paid_only: bool = False,
    requires_sponsorship: bool = False,
    sources: list[str] | None = None,
    custom_rss_urls: list[str] | None = None,
    limit: int = 25,
    bypass_cache: bool = False,
    *,
    registry: dict[str, Any] | None = None,
    fetcher: HttpFetcher | None = None,
    cache: TTLCache | None = None,
) -> dict[str, Any]:
    """Parse a CV, combine with any filter overrides, scan free public sources, and rank best matches."""
    profile: CandidateProfile = parse_cv(cv_path=cv_path, cv_text=cv_text)

    effective_ed = education_level or (
        profile.education_level if profile.education_level != "unknown" else "any"
    )
    merged_skills = list(dict.fromkeys([*(extra_skills or []), *profile.skills]))
    merged_domains = list(dict.fromkeys([*(domains or []), *profile.domains]))

    filters = SearchFilters(
        query=query,
        kind=kind,  # type: ignore[arg-type]
        skills=merged_skills,
        domains=merged_domains,
        location=location,
        remote_only=remote_only,
        education_level=effective_ed,  # type: ignore[arg-type]
        paid_only=paid_only,
        requires_sponsorship=requires_sponsorship,
        sources=sources or [],
        custom_rss_urls=custom_rss_urls or [],
        limit=max(1, min(limit, 100)),
        bypass_cache=bypass_cache,
    )

    raw_opps, statuses = await fetch_from_sources(
        filters=filters,
        registry=registry,
        fetcher=fetcher,
        cache=cache,
    )
    scored = filter_and_score_opportunities(raw_opps, filters=filters, profile=profile)
    response = SearchResponse(
        filters_applied=filters,
        profile=profile,
        total_candidates_scanned=len(raw_opps),
        total_matched=len(scored),
        results=scored[: filters.limit],
        source_statuses=statuses,
    )
    return response.model_dump()


def svc_save_opportunity(
    title: str,
    organization: str,
    kind: str,
    url: str,
    source: str = "manual",
    status: str = "saved",
    deadline: str | None = None,
    location: str | None = None,
    match_score: float | None = None,
    notes: str = "",
    tags: list[str] | None = None,
    opportunity_id: str | None = None,
    *,
    tracker: OpportunityTracker | None = None,
) -> dict[str, Any]:
    trk = tracker or OpportunityTracker()
    record = trk.save(
        title=title,
        organization=organization,
        kind=kind,
        url=url,
        source=source,
        status=status,
        deadline=deadline,
        location=location,
        match_score=match_score,
        notes=notes,
        tags=tags,
        opportunity_id=opportunity_id,
    )
    return {"saved": record.model_dump(), "tracker_path": str(trk.store_path)}


def svc_list_tracked_opportunities(
    status: str | None = None,
    kind: str | None = None,
    *,
    tracker: OpportunityTracker | None = None,
) -> dict[str, Any]:
    trk = tracker or OpportunityTracker()
    items = trk.list(status=status, kind=kind)
    return {
        "total": len(items),
        "tracker_path": str(trk.store_path),
        "items": [i.model_dump() for i in items],
    }


def svc_update_tracked_opportunity(
    opportunity_id: str,
    status: str | None = None,
    notes: str | None = None,
    deadline: str | None = None,
    tags: list[str] | None = None,
    *,
    tracker: OpportunityTracker | None = None,
) -> dict[str, Any]:
    trk = tracker or OpportunityTracker()
    updated = trk.update(
        opportunity_id=opportunity_id,
        status=status,
        notes=notes,
        deadline=deadline,
        tags=tags,
    )
    return {"updated": updated.model_dump()}


def svc_export_tracked_opportunities(
    format: str = "markdown",
    status: str | None = None,
    output_path: str | None = None,
    *,
    tracker: OpportunityTracker | None = None,
) -> dict[str, Any]:
    trk = tracker or OpportunityTracker()
    rendered = trk.export(fmt=format, status=status)
    written_to = None
    if output_path:
        dest = Path(output_path).expanduser().resolve()
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(rendered, encoding="utf-8")
        written_to = str(dest)
    return {"format": format, "written_to": written_to, "content": rendered}


# ---------------------------------------------------------------------------
# FastMCP server definition
# ---------------------------------------------------------------------------


def create_mcp_server() -> Any:
    """Create and configure the MCP server instance (supports both mcp 2.x MCPServer and 1.x FastMCP)."""
    try:
        from mcp.server.mcpserver import MCPServer as ServerClass  # type: ignore[import-not-found]
    except ImportError:
        from mcp.server.fastmcp import FastMCP as ServerClass  # type: ignore[import-not-found]

    mcp = ServerClass(
        "opportunity-scanner",
        instructions=(
            "Search and rank internships and extracurricular activities (hackathons, fellowships, "
            "research programs, competitions, volunteering, scholarships, open-source programs) "
            "using a candidate's CV or stated filters across free public APIs and feeds."
        ),
    )

    @mcp.tool(name="parse_cv")
    def parse_cv_tool(cv_path: str | None = None, cv_text: str | None = None) -> dict[str, Any]:
        """Extract a structured candidate profile (skills, education, majors, domains, locations,
        prior activities, suggested queries) from a local PDF/DOCX/TXT/Markdown CV or pasted text."""
        return svc_parse_cv(cv_path=cv_path, cv_text=cv_text)

    @mcp.tool()
    def list_sources() -> dict[str, Any]:
        """List all available free public opportunity sources (zero API keys required)."""
        return svc_list_sources()

    @mcp.tool()
    async def search_opportunities(
        query: str | None = None,
        kind: str = "all",
        skills: list[str] | None = None,
        domains: list[str] | None = None,
        location: str | None = None,
        remote_only: bool = False,
        education_level: str = "any",
        paid_only: bool = False,
        requires_sponsorship: bool = False,
        sources: list[str] | None = None,
        custom_rss_urls: list[str] | None = None,
        limit: int = 25,
        bypass_cache: bool = False,
    ) -> dict[str, Any]:
        """Search internships and extracurricular activities with stated filters across free public APIs/feeds.

        Args:
            query: Keywords, role, or topic (e.g. 'machine learning', 'robotics', 'climate').
            kind: One of all, internship, extracurricular, hackathon, fellowship, research,
                  competition, volunteering, open_source, scholarship, conference.
            skills: List of skills/technologies to match (e.g. ['Python', 'PyTorch', 'React']).
            domains: Target fields (e.g. ['ai_ml', 'software_engineering', 'finance_quant']).
            location: City, country, or region (e.g. 'Europe', 'United States', 'Germany', 'Remote').
            remote_only: If true, return only remote/online opportunities.
            education_level: One of any, high_school, undergraduate, masters, phd.
            paid_only: If true, return only paid/funded opportunities.
            requires_sponsorship: If true, exclude listings that explicitly state no visa sponsorship.
            sources: Optional subset of source IDs from list_sources().
            custom_rss_urls: Optional extra RSS/Atom URLs (e.g. university boards or club feeds).
            limit: Maximum number of ranked results (1-100, default 25).
            bypass_cache: Force fresh HTTP fetches ignoring the 15-minute TTL cache.
        """
        return await svc_search_opportunities(
            query=query,
            kind=kind,
            skills=skills,
            domains=domains,
            location=location,
            remote_only=remote_only,
            education_level=education_level,
            paid_only=paid_only,
            requires_sponsorship=requires_sponsorship,
            sources=sources,
            custom_rss_urls=custom_rss_urls,
            limit=limit,
            bypass_cache=bypass_cache,
        )

    @mcp.tool()
    async def match_opportunities_to_cv(
        cv_path: str | None = None,
        cv_text: str | None = None,
        query: str | None = None,
        kind: str = "all",
        extra_skills: list[str] | None = None,
        domains: list[str] | None = None,
        location: str | None = None,
        remote_only: bool = False,
        education_level: str | None = None,
        paid_only: bool = False,
        requires_sponsorship: bool = False,
        sources: list[str] | None = None,
        custom_rss_urls: list[str] | None = None,
        limit: int = 25,
        bypass_cache: bool = False,
    ) -> dict[str, Any]:
        """Parse a CV (PDF/DOCX/TXT/MD file path or pasted text), apply any additional filters,
        scan free public sources, and return ranked internships & extracurricular activities with
        0-100 match scores, matched skills, missing skills, and eligibility notes."""
        return await svc_match_opportunities_to_cv(
            cv_path=cv_path,
            cv_text=cv_text,
            query=query,
            kind=kind,
            extra_skills=extra_skills,
            domains=domains,
            location=location,
            remote_only=remote_only,
            education_level=education_level,
            paid_only=paid_only,
            requires_sponsorship=requires_sponsorship,
            sources=sources,
            custom_rss_urls=custom_rss_urls,
            limit=limit,
            bypass_cache=bypass_cache,
        )

    @mcp.tool()
    def save_opportunity(
        title: str,
        organization: str,
        kind: str,
        url: str,
        source: str = "manual",
        status: str = "saved",
        deadline: str | None = None,
        location: str | None = None,
        match_score: float | None = None,
        notes: str = "",
        tags: list[str] | None = None,
        opportunity_id: str | None = None,
    ) -> dict[str, Any]:
        """Save or upsert an opportunity into the user's local application tracker."""
        return svc_save_opportunity(
            title=title,
            organization=organization,
            kind=kind,
            url=url,
            source=source,
            status=status,
            deadline=deadline,
            location=location,
            match_score=match_score,
            notes=notes,
            tags=tags,
            opportunity_id=opportunity_id,
        )

    @mcp.tool()
    def list_tracked_opportunities(
        status: str | None = None,
        kind: str | None = None,
    ) -> dict[str, Any]:
        """List opportunities saved in the local application tracker, optionally filtered by status or kind."""
        return svc_list_tracked_opportunities(status=status, kind=kind)

    @mcp.tool()
    def update_tracked_opportunity(
        opportunity_id: str,
        status: str | None = None,
        notes: str | None = None,
        deadline: str | None = None,
        tags: list[str] | None = None,
    ) -> dict[str, Any]:
        """Update the status (saved, interested, preparing, applied, interviewing, accepted, rejected),
        notes, deadline, or tags of a tracked opportunity."""
        return svc_update_tracked_opportunity(
            opportunity_id=opportunity_id,
            status=status,
            notes=notes,
            deadline=deadline,
            tags=tags,
        )

    @mcp.tool()
    def export_tracked_opportunities(
        format: str = "markdown",
        status: str | None = None,
        output_path: str | None = None,
    ) -> dict[str, Any]:
        """Export tracked opportunities as a Markdown table or CSV string (and optionally write to disk)."""
        return svc_export_tracked_opportunities(
            format=format,
            status=status,
            output_path=output_path,
        )

    @mcp.resource("scanner://sources")
    def sources_resource() -> str:
        """JSON catalog of all free public sources registered in Opportunity Scanner."""
        return json.dumps(svc_list_sources(), indent=2)

    @mcp.resource("scanner://curated-programs")
    def curated_programs_resource() -> str:
        """Built-in curated catalog of recurring global extracurriculars, research programs, and fellowships."""
        return CURATED_PROGRAMS_FILE.read_text(encoding="utf-8")

    return mcp


def main() -> None:
    """CLI entrypoint to run the Opportunity Scanner FastMCP server over stdio."""
    server = create_mcp_server()
    server.run()


if __name__ == "__main__":
    main()
