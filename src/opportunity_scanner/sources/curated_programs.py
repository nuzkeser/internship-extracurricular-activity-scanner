"""Built-in curated catalog of flagship recurring extracurriculars, fellowships, research, and open-source programs."""

from __future__ import annotations

import json
from pathlib import Path

from ..models import Opportunity, SearchFilters
from .base import HttpFetcher, OpportunitySource, SourceMetadata

DATA_FILE = Path(__file__).resolve().parents[3] / "data" / "curated_programs.json"


class CuratedProgramsSource(OpportunitySource):
    """Loads structured flagship global extracurricular, research, fellowship, and competition programs."""

    metadata = SourceMetadata(
        id="curated_programs",
        name="Curated Global Extracurricular & Fellowship Catalog",
        description="Built-in structured catalog of recurring flagship programs (GSoC, Outreachy, LFX, MLH Fellowship, CERN, DAAD RISE, NSF REU, ETH SSR, ICPC, Kaggle, iGEM, UN Volunteers, Erasmus+, MATS, WorldQuant IQC, etc.).",
        kinds=(
            "open_source",
            "fellowship",
            "research",
            "competition",
            "hackathon",
            "volunteering",
            "conference",
            "scholarship",
            "internship",
            "extracurricular",
        ),
        regions=("Global", "Remote", "Europe", "United States"),
        requires_api_key=False,
        homepage="https://github.com/nuzkeser/internship-extracurricular-activity-scanner",
    )

    def __init__(self, data_path: Path | None = None) -> None:
        self.data_path = data_path or DATA_FILE

    async def fetch(self, fetcher: HttpFetcher, filters: SearchFilters) -> list[Opportunity]:
        raw = json.loads(self.data_path.read_text(encoding="utf-8"))
        return [
            Opportunity(
                id=item["id"],
                title=item["title"],
                organization=item["organization"],
                kind=item["kind"],
                source="curated_programs",
                url=item["url"],
                description=item.get("description", ""),
                locations=item.get("locations", ["Global"]),
                remote=bool(item.get("remote", False)),
                tags=item.get("tags", []),
                domains=item.get("domains", []),
                education_levels=item.get("education_levels", ["any"]),
                paid=item.get("paid"),
                term=item.get("term"),
            )
            for item in raw
        ]
