"""Source registry and concurrent multi-source fetching orchestrator."""

from __future__ import annotations

import asyncio

from ..cache import TTLCache
from ..models import Opportunity, SearchFilters, SourceStatus
from .arbeitnow import ArbeitnowSource
from .base import HttpFetcher, OpportunitySource, SourceMetadata
from .codeforces import CodeforcesSource
from .curated_programs import CuratedProgramsSource
from .devpost import DevpostSource
from .jobicy import JobicySource
from .remotive import RemotiveSource
from .rss_feeds import PublicRSSSource
from .simplify_jobs import SimplifyJobsSource
from .themuse import TheMuseSource


def build_default_registry() -> dict[str, OpportunitySource]:
    """Instantiate all built-in free public opportunity sources."""
    sources: list[OpportunitySource] = [
        SimplifyJobsSource(),
        ArbeitnowSource(),
        RemotiveSource(),
        TheMuseSource(),
        JobicySource(),
        DevpostSource(),
        CodeforcesSource(),
        PublicRSSSource(),
        CuratedProgramsSource(),
    ]
    return {src.metadata.id: src for src in sources}


def list_source_metadata(registry: dict[str, OpportunitySource] | None = None) -> list[SourceMetadata]:
    reg = registry or build_default_registry()
    return [src.metadata for src in reg.values()]


async def fetch_from_sources(
    filters: SearchFilters,
    registry: dict[str, OpportunitySource] | None = None,
    fetcher: HttpFetcher | None = None,
    cache: TTLCache | None = None,
) -> tuple[list[Opportunity], list[SourceStatus]]:
    """Concurrently fetch opportunities from all relevant sources with caching and error isolation."""
    reg = registry or build_default_registry()
    http = fetcher or HttpFetcher()
    ttl_cache = cache if cache is not None else TTLCache()

    selected: list[OpportunitySource] = []
    statuses: list[SourceStatus] = []

    if filters.sources:
        for sid in filters.sources:
            src = reg.get(sid)
            if src is None:
                statuses.append(
                    SourceStatus(source=sid, ok=False, error=f"Unknown source id '{sid}'")
                )
            else:
                selected.append(src)
    else:
        selected = [src for src in reg.values() if src.supports_kind(filters.kind)]
        # Always include rss_feeds if user supplied custom_rss_urls
        if filters.custom_rss_urls and "rss_feeds" in reg and reg["rss_feeds"] not in selected:
            selected.append(reg["rss_feeds"])

    async def _fetch_one(src: OpportunitySource) -> tuple[list[Opportunity], SourceStatus]:
        key = src.cache_key(filters)
        # Do not cache local static catalog to keep edits immediate
        use_cache = (not filters.bypass_cache) and (src.metadata.id != "curated_programs")
        if use_cache:
            cached = ttl_cache.get(key)
            if isinstance(cached, list):
                opps = [Opportunity.model_validate(item) for item in cached]
                return opps, SourceStatus(
                    source=src.metadata.id,
                    ok=True,
                    fetched_count=len(opps),
                    from_cache=True,
                )

        try:
            opps = await src.fetch(http, filters)
            if use_cache and opps:
                ttl_cache.set(key, [o.model_dump() for o in opps])
            return opps, SourceStatus(
                source=src.metadata.id,
                ok=True,
                fetched_count=len(opps),
                from_cache=False,
            )
        except Exception as exc:
            return [], SourceStatus(
                source=src.metadata.id,
                ok=False,
                fetched_count=0,
                from_cache=False,
                error=str(exc),
            )

    results = await asyncio.gather(*(_fetch_one(src) for src in selected))

    all_opps: list[Opportunity] = []
    for opps, status in results:
        all_opps.extend(opps)
        statuses.append(status)

    return all_opps, statuses
