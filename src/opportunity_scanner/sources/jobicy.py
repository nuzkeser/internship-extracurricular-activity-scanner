"""Jobicy free public remote jobs API filtered for internships and junior/student roles."""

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

JOBICY_URL = "https://jobicy.com/api/v2/remote-jobs"


class JobicySource(OpportunitySource):
    """Fetches remote internship listings from Jobicy's free public JSON API."""

    metadata = SourceMetadata(
        id="jobicy",
        name="Jobicy Remote Jobs API",
        description="Free keyless API for global remote jobs filtered to internship and trainee roles.",
        kinds=("internship",),
        regions=("Remote", "Global", "Europe", "United States"),
        requires_api_key=False,
        homepage="https://jobicy.com/",
    )

    async def fetch(self, fetcher: HttpFetcher, filters: SearchFilters) -> list[Opportunity]:
        payload = await fetcher.get_json(JOBICY_URL, params={"count": 50, "tag": "intern"})
        items = payload.get("jobs") if isinstance(payload, dict) else []
        return self.parse_payload(items or [])

    @classmethod
    def parse_payload(cls, items: list[dict[str, Any]]) -> list[Opportunity]:
        opportunities: list[Opportunity] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            title = str(item.get("jobTitle") or "").strip()
            company = str(item.get("companyName") or "").strip()
            url = str(item.get("url") or "").strip()
            if not title or not url:
                continue

            industries = item.get("jobIndustry") or []
            if isinstance(industries, str):
                industries = [industries]
            job_types = item.get("jobType") or []
            if isinstance(job_types, str):
                job_types = [job_types]
            tags = [strip_html(str(t), 60) for t in [*industries, *job_types] if str(t).strip()]
            desc = strip_html(str(item.get("jobExcerpt") or item.get("jobDescription") or ""), max_length=700)

            level = str(item.get("jobLevel") or "").lower()
            if not (is_internship_listing(title, tags, desc) or "intern" in level):
                continue

            geo = str(item.get("jobGeo") or "Worldwide").strip()
            locations = [geo]
            if "remote" not in geo.lower():
                locations.append("Remote")
            pub_date = str(item.get("pubDate") or "")[:10] or None
            has_salary = bool(item.get("annualSalaryMin") or item.get("annualSalaryMax"))

            opportunities.append(
                Opportunity(
                    id=stable_id("jobicy", str(item.get("id") or url)),
                    title=strip_html(title, 200),
                    organization=strip_html(company, 120) or "Unknown",
                    kind="internship",
                    source="jobicy",
                    url=url,
                    description=desc,
                    locations=locations,
                    remote=True,
                    tags=list(dict.fromkeys(tags)),
                    domains=infer_domains_from_text(f"{title} {' '.join(tags)} {desc}"),
                    education_levels=["undergraduate", "masters"],
                    paid=True if has_salary else None,
                    posted_at=pub_date,
                )
            )
        return opportunities
