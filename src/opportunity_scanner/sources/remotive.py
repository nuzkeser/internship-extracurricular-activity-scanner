"""Remotive free public API for remote internships and entry-level roles."""

from __future__ import annotations

from typing import Any

from ..models import Opportunity, SearchFilters
from .base import (
    HttpFetcher,
    OpportunitySource,
    SourceMetadata,
    infer_domains_from_text,
    is_internship_listing,
    stable_id,
    strip_html,
)

REMOTIVE_URL = "https://remotive.com/api/remote-jobs"


class RemotiveSource(OpportunitySource):
    """Fetches remote internship listings from Remotive's free public API."""

    metadata = SourceMetadata(
        id="remotive",
        name="Remotive Remote Jobs API",
        description="Free keyless API for global remote software, data, design, marketing, and product internships.",
        kinds=("internship",),
        regions=("Remote", "Global", "United States", "Europe"),
        requires_api_key=False,
        homepage="https://remotive.com/",
    )

    def cache_key(self, filters: SearchFilters) -> str:
        q = (filters.query or "intern").strip().lower()
        return f"source:remotive:{q}"

    async def fetch(self, fetcher: HttpFetcher, filters: SearchFilters) -> list[Opportunity]:
        search_term = "intern"
        if filters.query and "intern" in filters.query.lower():
            search_term = filters.query.strip()
        payload = await fetcher.get_json(REMOTIVE_URL, params={"search": search_term, "limit": 50})
        jobs = payload.get("jobs") if isinstance(payload, dict) else []
        return self.parse_payload(jobs or [])

    @classmethod
    def parse_payload(cls, items: list[dict[str, Any]]) -> list[Opportunity]:
        opportunities: list[Opportunity] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "").strip()
            company = str(item.get("company_name") or "").strip()
            url = str(item.get("url") or "").strip()
            if not title or not url:
                continue

            tags = [str(t).strip() for t in (item.get("tags") or []) if str(t).strip()]
            category = str(item.get("category") or "").strip()
            if category:
                tags.insert(0, category)
            desc = strip_html(str(item.get("description") or ""), max_length=700)

            job_type = str(item.get("job_type") or "").strip()
            if not (is_internship_listing(title, tags, desc) or "intern" in job_type.lower()):
                continue

            loc = str(item.get("candidate_required_location") or "Worldwide").strip()
            locations = [loc]
            if "remote" not in loc.lower():
                locations.append("Remote")

            salary = str(item.get("salary") or "").strip()
            pub_date = str(item.get("publication_date") or "")[:10] or None

            opportunities.append(
                Opportunity(
                    id=stable_id("remotive", str(item.get("id") or url)),
                    title=title,
                    organization=company or "Unknown",
                    kind="internship",
                    source="remotive",
                    url=url,
                    description=desc,
                    locations=locations,
                    remote=True,
                    tags=list(dict.fromkeys(tags)),
                    domains=infer_domains_from_text(f"{title} {category} {' '.join(tags)} {desc}"),
                    education_levels=["undergraduate", "masters"],
                    paid=True if salary else None,
                    posted_at=pub_date,
                )
            )
        return opportunities
