"""The Muse public v2 API filtered to Internship-level positions."""

from __future__ import annotations

from typing import Any

from ..models import Opportunity, SearchFilters
from .base import HttpFetcher, OpportunitySource, SourceMetadata, infer_domains_from_text, stable_id, strip_html

THEMUSE_URL = "https://www.themuse.com/api/public/jobs"


class TheMuseSource(OpportunitySource):
    """Fetches public internship openings from The Muse v2 API without an API key."""

    metadata = SourceMetadata(
        id="themuse",
        name="The Muse Public Internships API",
        description="Free public job API queried specifically for level=Internship across tech, finance, design, science, and policy.",
        kinds=("internship",),
        regions=("United States", "Europe", "Remote", "Global"),
        requires_api_key=False,
        homepage="https://www.themuse.com/",
    )

    def cache_key(self, filters: SearchFilters) -> str:
        loc = (filters.location or "all").strip().lower()
        return f"source:themuse:{loc}"

    async def fetch(self, fetcher: HttpFetcher, filters: SearchFilters) -> list[Opportunity]:
        params: dict[str, Any] = {"level": "Internship", "page": 1}
        if filters.location and filters.location.lower() == "remote":
            params["location"] = "Flexible / Remote"
        payload = await fetcher.get_json(THEMUSE_URL, params=params)
        items = payload.get("results") if isinstance(payload, dict) else []
        return self.parse_payload(items or [])

    @classmethod
    def parse_payload(cls, items: list[dict[str, Any]]) -> list[Opportunity]:
        opportunities: list[Opportunity] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            title = str(item.get("name") or "").strip()
            company_obj = item.get("company") or {}
            company = str(company_obj.get("name") if isinstance(company_obj, dict) else "").strip()
            refs = item.get("refs") or {}
            url = str(refs.get("landing_page") if isinstance(refs, dict) else "").strip()
            if not title or not url:
                continue

            locs = [
                str(loc.get("name")).strip()
                for loc in (item.get("locations") or [])
                if isinstance(loc, dict) and loc.get("name")
            ]
            remote = any("remote" in loc.lower() or "flexible" in loc.lower() for loc in locs)
            cats = [
                str(cat.get("name")).strip()
                for cat in (item.get("categories") or [])
                if isinstance(cat, dict) and cat.get("name")
            ]
            desc = strip_html(str(item.get("contents") or ""), max_length=700)
            pub_date = str(item.get("publication_date") or "")[:10] or None

            opportunities.append(
                Opportunity(
                    id=stable_id("themuse", str(item.get("id") or url)),
                    title=title,
                    organization=company or "Unknown",
                    kind="internship",
                    source="themuse",
                    url=url,
                    description=desc,
                    locations=locs or ["Unspecified"],
                    remote=remote,
                    tags=cats,
                    domains=infer_domains_from_text(f"{title} {' '.join(cats)} {desc}"),
                    education_levels=["undergraduate", "masters"],
                    posted_at=pub_date,
                )
            )
        return opportunities
