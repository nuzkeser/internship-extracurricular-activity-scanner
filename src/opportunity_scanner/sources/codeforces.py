"""Codeforces official public API for upcoming competitive programming contests."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from ..models import Opportunity, SearchFilters
from .base import HttpFetcher, OpportunitySource, SourceMetadata, stable_id

CODEFORCES_URL = "https://codeforces.com/api/contest.list"


class CodeforcesSource(OpportunitySource):
    """Fetches upcoming competitive programming contests from Codeforces."""

    metadata = SourceMetadata(
        id="codeforces",
        name="Codeforces Upcoming Contests",
        description="Official keyless Codeforces JSON API listing upcoming global algorithmic programming competitions.",
        kinds=("competition", "extracurricular"),
        regions=("Remote", "Global"),
        requires_api_key=False,
        homepage="https://codeforces.com/contests",
    )

    async def fetch(self, fetcher: HttpFetcher, filters: SearchFilters) -> list[Opportunity]:
        payload = await fetcher.get_json(CODEFORCES_URL, params={"gym": "false"})
        if not isinstance(payload, dict) or payload.get("status") != "OK":
            return []
        return self.parse_payload(payload.get("result") or [])

    @classmethod
    def parse_payload(cls, items: list[dict[str, Any]]) -> list[Opportunity]:
        opportunities: list[Opportunity] = []
        upcoming = [c for c in items if isinstance(c, dict) and c.get("phase") == "BEFORE"]
        upcoming.sort(key=lambda c: c.get("startTimeSeconds") or 0)

        for contest in upcoming[:15]:
            cid = contest.get("id")
            name = str(contest.get("name") or "").strip()
            if not cid or not name:
                continue

            start_ts = contest.get("startTimeSeconds")
            start_str = None
            if isinstance(start_ts, (int, float)):
                start_str = datetime.fromtimestamp(start_ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            duration_min = int((contest.get("durationSeconds") or 7200) // 60)

            opportunities.append(
                Opportunity(
                    id=stable_id("codeforces", str(cid)),
                    title=name,
                    organization="Codeforces",
                    kind="competition",
                    source="codeforces",
                    url=f"https://codeforces.com/contest/{cid}",
                    description=f"Upcoming global online competitive programming contest ({duration_min} minutes). Great for algorithms, data structures, and ICPC/technical interview prep.",
                    locations=["Remote", "Global"],
                    remote=True,
                    tags=["Competitive Programming", "Algorithms", "C++", "Python", "Java"],
                    domains=["software_engineering", "research_academia"],
                    education_levels=["high_school", "undergraduate", "masters", "phd", "any"],
                    paid=False,
                    deadline=start_str,
                    term=start_str,
                )
            )
        return opportunities
