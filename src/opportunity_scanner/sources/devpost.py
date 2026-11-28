"""Devpost public hackathons JSON endpoint."""

from __future__ import annotations

from typing import Any

from ..models import Opportunity, SearchFilters
from .base import HttpFetcher, OpportunitySource, SourceMetadata, infer_domains_from_text, stable_id, strip_html

DEVPOST_URL = "https://devpost.com/api/hackathons"


class DevpostSource(OpportunitySource):
    """Fetches open and upcoming hackathons from Devpost's public JSON endpoint."""

    metadata = SourceMetadata(
        id="devpost",
        name="Devpost Hackathons",
        description="Public hackathon directory covering online and in-person student, AI, web, hardware, and social-impact hackathons.",
        kinds=("hackathon", "competition", "extracurricular"),
        regions=("Remote", "Global", "United States", "Europe"),
        requires_api_key=False,
        homepage="https://devpost.com/hackathons",
    )

    def cache_key(self, filters: SearchFilters) -> str:
        q = (filters.query or "").strip().lower()
        return f"source:devpost:{q}"

    async def fetch(self, fetcher: HttpFetcher, filters: SearchFilters) -> list[Opportunity]:
        params: dict[str, Any] = {"status[]": ["upcoming", "open"], "per_page": 30}
        if filters.query:
            params["search"] = filters.query
        payload = await fetcher.get_json(DEVPOST_URL, params=params)
        items = payload.get("hackathons") if isinstance(payload, dict) else []
        return self.parse_payload(items or [])

    @classmethod
    def parse_payload(cls, items: list[dict[str, Any]]) -> list[Opportunity]:
        opportunities: list[Opportunity] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "").strip()
            url = str(item.get("url") or "").strip()
            if not title or not url:
                continue

            org = str(item.get("organization_name") or "Devpost Community").strip()
            loc_obj = item.get("displayed_location") or {}
            loc_str = str(loc_obj.get("location") if isinstance(loc_obj, dict) else loc_obj or "Online").strip()
            remote = "online" in loc_str.lower() or "remote" in loc_str.lower()
            locations = ["Remote"] if remote else [loc_str or "Global"]

            themes = [
                str(t.get("name")).strip()
                for t in (item.get("themes") or [])
                if isinstance(t, dict) and t.get("name")
            ]
            prize = strip_html(str(item.get("prize_amount") or ""), 80)
            dates = str(item.get("submission_period_dates") or "").strip()
            time_left = str(item.get("time_left_to_submission") or "").strip()

            desc_parts = [f"Hackathon hosted by {org}."]
            if themes:
                desc_parts.append(f"Themes: {', '.join(themes)}.")
            if prize:
                desc_parts.append(f"Prizes: {prize}.")
            if dates:
                desc_parts.append(f"Submission period: {dates}.")
            description = " ".join(desc_parts)

            opportunities.append(
                Opportunity(
                    id=stable_id("devpost", str(item.get("id") or url)),
                    title=title,
                    organization=org,
                    kind="hackathon",
                    source="devpost",
                    url=url,
                    description=description,
                    locations=locations,
                    remote=remote,
                    tags=list(dict.fromkeys(["Hackathon", *themes])),
                    domains=infer_domains_from_text(f"{title} {' '.join(themes)} {description}") or ["software_engineering"],
                    education_levels=["high_school", "undergraduate", "masters", "phd", "any"],
                    paid=False,
                    deadline=dates or time_left or None,
                    term=dates or None,
                )
            )
        return opportunities
