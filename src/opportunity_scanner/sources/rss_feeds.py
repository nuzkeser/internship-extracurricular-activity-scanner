"""Public RSS/Atom feed source for fellowships, scholarships, volunteering, conferences, and custom feeds."""

from __future__ import annotations

import asyncio
import xml.etree.ElementTree as ET
from typing import Any

from ..models import Opportunity, SearchFilters
from .base import (
    HttpFetcher,
    OpportunitySource,
    SourceMetadata,
    infer_domains_from_text,
    infer_kind_from_text,
    stable_id,
    strip_html,
)

DEFAULT_PUBLIC_FEEDS: list[tuple[str, str]] = [
    ("Opportunities for Youth", "https://opportunitiesforyouth.org/feed/"),
    ("Opportunity Desk", "https://opportunitydesk.org/feed/"),
    ("Youth Opportunities", "https://www.youthop.com/feed"),
]


class PublicRSSSource(OpportunitySource):
    """Fetches opportunities from public youth/fellowship RSS feeds and optional user-supplied RSS/Atom URLs."""

    metadata = SourceMetadata(
        id="rss_feeds",
        name="Public Youth, Fellowship & Custom RSS Feeds",
        description="Aggregates free public RSS/Atom feeds (Opportunities for Youth, Opportunity Desk, Youth Opportunities) plus any custom RSS URLs provided in filters.",
        kinds=(
            "fellowship",
            "scholarship",
            "internship",
            "competition",
            "conference",
            "volunteering",
            "research",
            "extracurricular",
        ),
        regions=("Global", "Europe", "United States", "Remote"),
        requires_api_key=False,
        homepage="https://opportunitiesforyouth.org/",
    )

    def cache_key(self, filters: SearchFilters) -> str:
        custom = ",".join(sorted(filters.custom_rss_urls))
        return f"source:rss_feeds:{custom}"

    async def fetch(self, fetcher: HttpFetcher, filters: SearchFilters) -> list[Opportunity]:
        feeds: list[tuple[str, str]] = list(DEFAULT_PUBLIC_FEEDS)
        for idx, custom_url in enumerate(filters.custom_rss_urls, start=1):
            clean_url = custom_url.strip()
            if clean_url:
                feeds.append((f"Custom RSS #{idx}", clean_url))

        async def _load_one(feed_name: str, url: str) -> list[Opportunity]:
            xml_text = await fetcher.get_text(url)
            return self.parse_feed_xml(xml_text, feed_name=feed_name)

        tasks = [_load_one(name, url) for name, url in feeds]
        gathered = await asyncio.gather(*tasks, return_exceptions=True)

        opportunities: list[Opportunity] = []
        errors: list[str] = []
        for (name, _url), res in zip(feeds, gathered):
            if isinstance(res, Exception):
                errors.append(f"{name}: {res}")
            else:
                opportunities.extend(res)

        if not opportunities and errors:
            raise RuntimeError("; ".join(errors))
        return opportunities

    @classmethod
    def parse_feed_xml(cls, xml_text: str, feed_name: str = "RSS Feed") -> list[Opportunity]:
        root = _safe_fromstring(xml_text)
        items: list[Opportunity] = []

        # Support RSS 2.0 (<item>) and Atom (<entry>)
        entries = root.findall(".//item")
        is_atom = False
        if not entries:
            entries = [el for el in root.iter() if el.tag.endswith("}entry") or el.tag == "entry"]
            is_atom = True

        for entry in entries[:30]:
            title = _child_text(entry, "title")
            link = _extract_link(entry, is_atom=is_atom)
            if not title or not link:
                continue

            raw_desc = (
                _child_text(entry, "description")
                or _child_text(entry, "summary")
                or _child_text(entry, "content")
                or ""
            )
            desc = strip_html(raw_desc, max_length=700)
            pub_date = _child_text(entry, "pubDate") or _child_text(entry, "published") or _child_text(entry, "updated")
            categories = _extract_categories(entry)

            kind = infer_kind_from_text(title, f"{' '.join(categories)} {desc}", default="extracurricular")
            combined = f"{title} {' '.join(categories)} {desc}"
            lower = combined.lower()
            remote = any(w in lower for w in ("online", "remote", "virtual", "worldwide", "global"))
            paid = True if any(w in lower for w in ("fully funded", "stipend", "paid", "scholarship", "grant")) else None
            locations = _extract_feed_locations(combined, remote=remote)

            items.append(
                Opportunity(
                    id=stable_id("rss_feeds", link),
                    title=strip_html(title, 220),
                    organization=feed_name,
                    kind=kind,
                    source="rss_feeds",
                    url=link,
                    description=desc,
                    locations=locations,
                    remote=remote,
                    tags=list(dict.fromkeys(categories))[:10],
                    domains=infer_domains_from_text(combined),
                    education_levels=_infer_feed_education_levels(lower),
                    paid=paid,
                    posted_at=pub_date[:16] if pub_date else None,
                )
            )
        return items


def _safe_fromstring(xml_text: str) -> Any:
    try:
        from defusedxml import ElementTree as DefusedET  # type: ignore[import-not-found]

        return DefusedET.fromstring(xml_text)
    except ImportError:
        return ET.fromstring(xml_text)


def _child_text(parent: Any, local_name: str) -> str:
    for child in parent:
        tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
        if tag == local_name and child.text:
            return child.text.strip()
    return ""


def _extract_link(entry: Any, is_atom: bool) -> str:
    if not is_atom:
        return _child_text(entry, "link")
    for child in entry:
        tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
        if tag == "link":
            href = child.attrib.get("href")
            if href:
                return href.strip()
            if child.text:
                return child.text.strip()
    return ""


def _extract_categories(entry: Any) -> list[str]:
    cats: list[str] = []
    for child in entry:
        tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
        if tag == "category":
            val = (child.attrib.get("term") or child.text or "").strip()
            if val:
                cats.append(val)
    return cats


def _extract_feed_locations(text: str, remote: bool) -> list[str]:
    lower = text.lower()
    locs: list[str] = []
    for label in (
        "Europe", "Germany", "Switzerland", "United Kingdom", "France", "Netherlands",
        "United States", "Canada", "Japan", "Singapore", "Turkey", "Australia", "Global",
    ):
        if label.lower() in lower:
            locs.append(label)
    if remote and "Remote" not in locs:
        locs.append("Remote")
    return locs or ["Global"]


def _infer_feed_education_levels(lower: str) -> list[str]:
    levels: list[str] = []
    if "high school" in lower:
        levels.append("high_school")
    if "undergraduate" in lower or "bachelor" in lower:
        levels.append("undergraduate")
    if "master" in lower or "graduate" in lower:
        levels.append("masters")
    if "phd" in lower or "doctoral" in lower:
        levels.append("phd")
    return levels or ["any"]
