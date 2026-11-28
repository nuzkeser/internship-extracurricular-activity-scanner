"""Deterministic filtering, deduplication, and CV/filter-to-opportunity scoring engine."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from .cv_parser import SKILL_TAXONOMY
from .models import (
    EXTRACURRICULAR_KINDS,
    CandidateProfile,
    Opportunity,
    ScoredOpportunity,
    SearchFilters,
)

# Region expansion map so e.g. location="Europe" matches Germany, Berlin, Switzerland, etc.
REGION_ALIASES: dict[str, set[str]] = {
    "europe": {
        "europe", "eu", "emea", "germany", "berlin", "munich", "hamburg", "frankfurt",
        "france", "paris", "netherlands", "amsterdam", "switzerland", "zurich", "geneva",
        "lausanne", "united kingdom", "uk", "london", "spain", "madrid", "barcelona",
        "italy", "milan", "sweden", "stockholm", "belgium", "brussels", "poland", "ireland",
        "dublin", "austria", "vienna", "portugal", "lisbon", "denmark", "norway", "finland",
        "czech", "turkey", "türkiye", "istanbul", "ankara",
    },
    "eu": {
        "eu", "europe", "germany", "france", "netherlands", "spain", "italy", "sweden",
        "belgium", "poland", "ireland", "austria", "portugal", "denmark", "finland",
    },
    "united states": {
        "united states", "usa", "u.s.", "us", "new york", "nyc", "san francisco", "sf",
        "california", "ca", "seattle", "washington", "boston", "massachusetts", "austin",
        "texas", "chicago", "illinois", "berkeley", "los angeles", "atlanta", "virginia",
        "north america",
    },
    "usa": {
        "united states", "usa", "u.s.", "us", "new york", "san francisco", "california",
        "seattle", "boston", "austin", "texas", "chicago", "north america",
    },
    "us": {
        "united states", "usa", "u.s.", "us", "new york", "san francisco", "california",
        "seattle", "boston", "austin", "texas", "chicago", "north america",
    },
    "uk": {"united kingdom", "uk", "london", "manchester", "edinburgh", "cambridge", "oxford", "england"},
    "united kingdom": {"united kingdom", "uk", "london", "manchester", "edinburgh", "cambridge", "oxford", "england"},
    "turkey": {"turkey", "türkiye", "istanbul", "ankara", "izmir", "europe", "emea"},
    "canada": {"canada", "toronto", "vancouver", "montreal", "waterloo", "ottawa", "north america"},
    "remote": {"remote", "online", "virtual", "worldwide", "anywhere", "global"},
}

NO_SPONSORSHIP_RE = re.compile(
    r"does\s+not\s+offer\s+sponsorship|no\s+sponsorship|citizenship\s+required|must\s+be\s+authorized\s+without\s+sponsorship",
    re.IGNORECASE,
)


def deduplicate_opportunities(opportunities: list[Opportunity]) -> list[Opportunity]:
    """Deduplicate opportunities by normalized URL and (organization, title), keeping richer records."""
    by_key: dict[str, Opportunity] = {}

    for opp in opportunities:
        url_key = _normalize_url(opp.url)
        title_key = _normalize_org_title(opp.organization, opp.title)
        existing_key = url_key if url_key in by_key else (title_key if title_key in by_key else None)

        if existing_key is None:
            by_key[url_key] = opp
            by_key[title_key] = opp
        else:
            current = by_key[existing_key]
            if _richness_score(opp) > _richness_score(current):
                by_key[url_key] = opp
                by_key[title_key] = opp

    seen_ids: set[str] = set()
    unique: list[Opportunity] = []
    for opp in by_key.values():
        if opp.id not in seen_ids:
            seen_ids.add(opp.id)
            unique.append(opp)
    return unique


def filter_and_score_opportunities(
    opportunities: list[Opportunity],
    filters: SearchFilters,
    profile: CandidateProfile | None = None,
) -> list[ScoredOpportunity]:
    """Apply strict filter constraints and rank matching opportunities 0-100."""
    unique = deduplicate_opportunities(opportunities)

    target_skills = _merge_unique(filters.skills, profile.skills if profile else [])
    target_domains = _merge_unique(
        [d.lower().replace(" ", "_") for d in filters.domains],
        profile.domains if profile else [],
    )
    query_tokens = _tokenize_query(filters.query)

    scored: list[ScoredOpportunity] = []
    for opp in unique:
        if not _passes_hard_filters(opp, filters):
            continue

        result = _score_one(
            opp=opp,
            filters=filters,
            profile=profile,
            target_skills=target_skills,
            target_domains=target_domains,
            query_tokens=query_tokens,
        )

        # If the user supplied an explicit search query and there was ZERO match on query,
        # filter out unrelated noise unless it has strong skill/domain alignment.
        if query_tokens and result.score < 20.0:
            continue

        scored.append(result)

    scored.sort(
        key=lambda item: (
            -item.score,
            -(1 if item.opportunity.posted_at else 0),
            item.opportunity.title.lower(),
        )
    )
    return scored


def _passes_hard_filters(opp: Opportunity, filters: SearchFilters) -> bool:
    # 1. Kind filter
    if filters.kind == "internship":
        if opp.kind != "internship":
            return False
    elif filters.kind == "extracurricular":
        if opp.kind not in EXTRACURRICULAR_KINDS:
            return False
    elif filters.kind != "all":
        if opp.kind != filters.kind:
            return False

    # 2. Remote-only filter
    if filters.remote_only and not opp.remote:
        return False

    # 3. Paid-only filter
    if filters.paid_only and opp.paid is not True:
        return False

    # 4. Visa sponsorship filter
    if filters.requires_sponsorship and opp.sponsorship:
        if NO_SPONSORSHIP_RE.search(opp.sponsorship):
            return False

    # 5. Education level filter
    if filters.education_level != "any" and opp.education_levels:
        if "any" not in opp.education_levels and filters.education_level not in opp.education_levels:
            return False

    # 6. Location filter
    if filters.location:
        if not _location_matches(opp, filters.location):
            return False

    return True


def _location_matches(opp: Opportunity, requested_location: str) -> bool:
    req = requested_location.strip().lower()
    if not req:
        return True

    opp_locs_text = " ".join(opp.locations).lower()
    if req == "remote":
        return opp.remote or "remote" in opp_locs_text or "online" in opp_locs_text

    # Global/worldwide remote opportunities are eligible from anywhere
    if opp.remote and any(w in opp_locs_text for w in ("global", "worldwide", "anywhere", "remote")):
        return True
    if "global" in opp_locs_text or "worldwide" in opp_locs_text:
        return True

    if req in opp_locs_text:
        return True

    aliases = REGION_ALIASES.get(req)
    if aliases:
        return any(alias in opp_locs_text for alias in aliases)

    # Reverse check: requested city/country inside a broader region label (e.g. requested "Berlin" vs opp "Europe")
    for region, members in REGION_ALIASES.items():
        if req in members and region in opp_locs_text:
            return True

    return False


def _score_one(
    opp: Opportunity,
    filters: SearchFilters,
    profile: CandidateProfile | None,
    target_skills: list[str],
    target_domains: list[str],
    query_tokens: list[str],
) -> ScoredOpportunity:
    title_lower = opp.title.lower()
    org_lower = opp.organization.lower()
    tags_lower = " ".join(opp.tags).lower()
    desc_lower = opp.description.lower()
    searchable = f"{title_lower} {org_lower} {tags_lower} {desc_lower}"

    reasons: list[str] = []
    eligibility_notes: list[str] = []

    # --- 1. Skill matching (up to 40 points) ---
    opp_skills = _detect_skills_in_text(f"{opp.title} {' '.join(opp.tags)} {opp.description}")
    target_skill_map = {s.lower(): s for s in target_skills}

    matched_skills: list[str] = []
    for skill_lower, canonical in target_skill_map.items():
        if _skill_present(skill_lower, searchable):
            matched_skills.append(canonical)

    matched_lower = {s.lower() for s in matched_skills}
    missing_skills = [s for s in opp_skills if s.lower() not in matched_lower][:6]

    skill_score = 0.0
    if target_skills:
        if matched_skills:
            # Reward both count of matched skills and coverage of opportunity's required skills
            denom = max(1, min(len(opp_skills) if opp_skills else 4, 5))
            ratio = min(1.0, len(matched_skills) / denom)
            skill_score = 16.0 + (24.0 * ratio)
            reasons.append(f"Matches {len(matched_skills)} skill(s): {', '.join(matched_skills[:5])}")
        elif not opp_skills:
            # Neutral partial credit when opportunity doesn't list explicit tech stack
            skill_score = 10.0
    else:
        skill_score = 18.0

    # --- 2. Domain alignment (up to 25 points) ---
    matched_domains: list[str] = []
    opp_domains_lower = {d.lower() for d in opp.domains}
    for dom in target_domains:
        dom_norm = dom.lower().replace(" ", "_")
        if dom_norm in opp_domains_lower or dom.lower().replace("_", " ") in searchable:
            matched_domains.append(dom)

    domain_score = 0.0
    if target_domains:
        if matched_domains:
            domain_score = 15.0 + min(10.0, 5.0 * len(matched_domains))
            pretty = ", ".join(d.replace("_", " ") for d in matched_domains[:3])
            reasons.append(f"Domain fit: {pretty}")
    else:
        domain_score = 15.0

    # --- 3. Query relevance (up to 25 points) ---
    query_score = 0.0
    if query_tokens:
        title_hits = sum(1 for tok in query_tokens if tok in title_lower or tok in tags_lower)
        body_hits = sum(1 for tok in query_tokens if tok in searchable)
        if body_hits > 0:
            coverage = body_hits / len(query_tokens)
            title_bonus = min(10.0, (title_hits / len(query_tokens)) * 10.0)
            query_score = (15.0 * coverage) + title_bonus
            reasons.append(f"Matches query keywords ({body_hits}/{len(query_tokens)})")
    else:
        query_score = 15.0

    # --- 4. Location, remote, education & freshness bonuses (up to 10 points) ---
    bonus = 0.0
    if filters.location:
        if _location_matches(opp, filters.location):
            bonus += 4.0
            reasons.append(f"Location compatible with {filters.location}")
    elif profile and profile.locations:
        if any(_location_matches(opp, loc) for loc in profile.locations):
            bonus += 3.0
            reasons.append("Matches CV location")

    if opp.remote:
        bonus += 2.0
        eligibility_notes.append("Remote / online eligible")

    effective_ed = filters.education_level
    if effective_ed == "any" and profile and profile.education_level != "unknown":
        effective_ed = profile.education_level  # type: ignore[assignment]

    if effective_ed != "any" and opp.education_levels:
        if effective_ed in opp.education_levels:
            bonus += 2.0
            eligibility_notes.append(f"Open to {effective_ed.replace('_', ' ')} students")
        elif "any" in opp.education_levels:
            bonus += 1.0
            eligibility_notes.append("Open to all education levels")
        else:
            eligibility_notes.append(
                f"Listed for: {', '.join(opp.education_levels)} (verify eligibility)"
            )

    if opp.paid is True:
        bonus += 1.0
        eligibility_notes.append("Paid / funded")
    elif opp.paid is False:
        eligibility_notes.append("Unpaid / competition or volunteer")

    if opp.sponsorship:
        eligibility_notes.append(f"Sponsorship: {opp.sponsorship}")

    if opp.posted_at:
        bonus += 1.0

    total_score = round(min(100.0, max(0.0, skill_score + domain_score + query_score + bonus)), 1)

    return ScoredOpportunity(
        opportunity=opp,
        score=total_score,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        matched_domains=matched_domains,
        match_reasons=reasons or [f"Relevant {opp.kind} from {opp.source}"],
        eligibility_notes=eligibility_notes,
    )


def _detect_skills_in_text(text: str) -> list[str]:
    found: list[str] = []
    for skill_map in SKILL_TAXONOMY.values():
        for canonical, patterns in skill_map.items():
            if any(re.search(pat, text, flags=re.IGNORECASE) for pat in patterns):
                found.append(canonical)
    return found


def _skill_present(skill_lower: str, searchable: str) -> bool:
    if len(skill_lower) <= 2:
        return bool(re.search(rf"(?<![\w+#]){re.escape(skill_lower)}(?![\w+#])", searchable))
    return skill_lower in searchable


def _tokenize_query(query: str | None) -> list[str]:
    if not query:
        return []
    stop = {"and", "or", "the", "for", "with", "in", "of", "to", "a", "an", "at"}
    tokens = re.findall(r"[a-zA-Z0-9+#.-]{2,}", query.lower())
    return [t for t in tokens if t not in stop]


def _merge_unique(primary: list[str], secondary: list[str]) -> list[str]:
    seen: set[str] = set()
    merged: list[str] = []
    for item in [*primary, *secondary]:
        clean = item.strip()
        if clean and clean.lower() not in seen:
            seen.add(clean.lower())
            merged.append(clean)
    return merged


def _normalize_url(url: str) -> str:
    parsed = urlparse(url.strip())
    host = parsed.netloc.lower().removeprefix("www.")
    path = parsed.path.rstrip("/").lower()
    return f"url:{host}{path}"


def _normalize_org_title(org: str, title: str) -> str:
    clean_org = re.sub(r"[^a-z0-9]+", "", org.lower())
    clean_title = re.sub(r"[^a-z0-9]+", "", title.lower())
    return f"ot:{clean_org}:{clean_title}"


def _richness_score(opp: Opportunity) -> int:
    return (
        len(opp.description)
        + len(opp.tags) * 20
        + len(opp.locations) * 10
        + (30 if opp.deadline else 0)
        + (20 if opp.sponsorship else 0)
    )
