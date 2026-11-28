"""Arbeitnow free public job board API (European & remote internships/working-student roles)."""

from __future__ import annotations

from datetime import datetime, timezone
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

ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"


class ArbeitnowSource(OpportunitySource):
    """Fetches European and remote internship / working-student listings from Arbeitnow."""

    metadata = SourceMetadata(
        id="arbeitnow",
        name="Arbeitnow Public Job Board",
        description="Free keyless API for European and remote tech/business internships, working student (Werkstudent), and trainee positions.",
        kinds=("internship",),
        regions=("Europe", "Germany", "EU", "Remote"),
        requires_api_key=False,
        homepage="https://www.arbeitnow.com/",
    )

    async def fetch(self, fetcher: HttpFetcher, filters: SearchFilters) -> list[Opportunity]:
        results: list[Opportunity] = []
        # Fetch first 2 pages for broader internship coverage while staying polite
        for page in (1, 2):
            payload = await fetcher.get_json(ARBEITNOW_URL, params={"page": page})
            items = payload.get("data") if isinstance(payload, dict) else []
            if not items:
                break
            results.extend(self.parse_payload(items))
        return results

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
            job_types = [str(t).strip() for t in (item.get("job_types") or []) if str(t).strip()]
            all_tags = list(dict.fromkeys([*tags, *job_types]))
            desc = strip_html(str(item.get("description") or ""), max_length=700)

            if not is_internship_listing(title, all_tags, desc):
                continue

            location = str(item.get("location") or "").strip()
            remote = bool(item.get("remote")) or ("remote" in location.lower())
            locations = [location] if location else (["Remote"] if remote else ["Europe"])
            if remote and not any("remote" in loc.lower() for loc in locations):
                locations.append("Remote")

            created_at = item.get("created_at")
            posted_at = None
            if isinstance(created_at, (int, float)):
                try:
                    posted_at = datetime.fromtimestamp(created_at, tz=timezone.utc).strftime("%Y-%m-%d")
                except (OverflowError, OSError, ValueError):
                    posted_at = None

            opportunities.append(
                Opportunity(
                    id=stable_id("arbeitnow", str(item.get("slug") or url)),
                    title=title,
                    organization=company or "Unknown",
                    kind="internship",
                    source="arbeitnow",
                    url=url,
                    description=desc,
                    locations=locations,
                    remote=remote,
                    tags=all_tags,
                    domains=infer_domains_from_text(f"{title} {' '.join(all_tags)} {desc}"),
                    education_levels=["undergraduate", "masters"],
                    posted_at=posted_at,
                )
            )
        return opportunities
