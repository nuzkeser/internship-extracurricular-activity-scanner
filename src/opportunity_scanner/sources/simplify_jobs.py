"""SimplifyJobs GitHub raw JSON source for tech/quant/hardware student internships."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from ..models import Opportunity, SearchFilters
from .base import HttpFetcher, OpportunitySource, SourceMetadata, infer_domains_from_text, stable_id

SIMPLIFY_URLS = [
    "https://raw.githubusercontent.com/SimplifyJobs/Summer2027-Internships/dev/.github/scripts/listings.json",
    "https://raw.githubusercontent.com/SimplifyJobs/Summer2026-Internships/dev/.github/scripts/listings.json",
]


class SimplifyJobsSource(OpportunitySource):
    """Fetches active student internship listings from SimplifyJobs GitHub JSON."""

    metadata = SourceMetadata(
        id="simplify_jobs",
        name="SimplifyJobs Internships (GitHub)",
        description="Community-maintained structured JSON feed of active tech, AI, quant, PM, and hardware student internships.",
        kinds=("internship",),
        regions=("United States", "Canada", "Remote", "Global"),
        requires_api_key=False,
        homepage="https://github.com/SimplifyJobs/Summer2027-Internships",
    )

    async def fetch(self, fetcher: HttpFetcher, filters: SearchFilters) -> list[Opportunity]:
        last_error: Exception | None = None
        data: Any = None
        for url in SIMPLIFY_URLS:
            try:
                payload = await fetcher.get_json(url)
                if isinstance(payload, list) and payload:
                    data = payload
                    break
            except Exception as exc:
                last_error = exc

        if data is None:
            if last_error:
                raise last_error
            return []

        return self.parse_payload(data)

    @classmethod
    def parse_payload(cls, items: list[dict[str, Any]]) -> list[Opportunity]:
        opportunities: list[Opportunity] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            if item.get("active") is False or item.get("is_visible") is False:
                continue

            title = str(item.get("title") or "").strip()
            company = str(item.get("company_name") or "").strip()
            url = str(item.get("url") or "").strip()
            if not title or not url:
                continue

            locations_raw = item.get("locations") or []
            locations = [str(loc).strip() for loc in locations_raw if str(loc).strip()]
            remote = any("remote" in loc.lower() for loc in locations)

            terms = [str(t).strip() for t in (item.get("terms") or []) if str(t).strip()]
            degrees = [str(d).strip() for d in (item.get("degrees") or []) if str(d).strip()]
            category = str(item.get("category") or "").strip()
            sponsorship = str(item.get("sponsorship") or "").strip() or None

            posted_at = _normalize_timestamp(item.get("date_posted"))
            tags = [t for t in [category, *terms, *degrees] if t]

            desc_parts = [f"{title} at {company or 'Unknown Company'}."]
            if category:
                desc_parts.append(f"Category: {category}.")
            if terms:
                desc_parts.append(f"Terms: {', '.join(terms)}.")
            if degrees:
                desc_parts.append(f"Degrees: {', '.join(degrees)}.")
            if sponsorship:
                desc_parts.append(f"Sponsorship: {sponsorship}.")
            description = " ".join(desc_parts)

            ed_levels = _map_degrees(degrees)
            domains = infer_domains_from_text(f"{title} {category} {description}")

            opportunities.append(
                Opportunity(
                    id=stable_id("simplify_jobs", str(item.get("id") or f"{company}:{title}:{url}")),
                    title=title,
                    organization=company or "Unknown",
                    kind="internship",
                    source="simplify_jobs",
                    url=url,
                    description=description,
                    locations=locations or ["Unspecified"],
                    remote=remote,
                    tags=tags,
                    domains=domains or ["software_engineering"],
                    education_levels=ed_levels,
                    paid=True,
                    sponsorship=sponsorship,
                    posted_at=posted_at,
                    term=", ".join(terms) if terms else None,
                )
            )
        return opportunities


def _normalize_timestamp(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(value, tz=timezone.utc).strftime("%Y-%m-%d")
        except (OverflowError, OSError, ValueError):
            return None
    return str(value)


def _map_degrees(degrees: list[str]) -> list[str]:
    mapped: list[str] = []
    joined = " ".join(degrees).lower()
    if any(tok in joined for tok in ("bachelor", "bs", "ba", "undergrad")):
        mapped.append("undergraduate")
    if any(tok in joined for tok in ("master", "ms", "ma", "mba", "meng")):
        mapped.append("masters")
    if any(tok in joined for tok in ("phd", "doctor")):
        mapped.append("phd")
    return mapped or ["undergraduate", "masters"]
