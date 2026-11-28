"""Base classes, HTTP fetcher, and shared normalization helpers for opportunity sources."""

from __future__ import annotations

import asyncio
import hashlib
import html
import json
import re
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from ..models import EXTRACURRICULAR_KINDS, Opportunity, OpportunityKind, SearchFilters

DEFAULT_USER_AGENT = "OpportunityScannerMCP/1.0 (+https://github.com/nuzkeser/internship-extracurricular-activity-scanner)"
DEFAULT_TIMEOUT_SECONDS = 12.0

INTERNSHIP_KEYWORDS_RE = re.compile(
    r"\b(?:intern(?:ship)?|werkstudent|working\s+student|trainee|co-?op|apprentice(?:ship)?|stagiaire|staj(?:yer)?|student\s+(?:worker|assistant|developer|engineer)|summer\s+analyst|praktikum)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SourceMetadata:
    """Static metadata describing a free public opportunity source."""

    id: str
    name: str
    description: str
    kinds: tuple[str, ...]
    regions: tuple[str, ...]
    requires_api_key: bool = False
    homepage: str = ""


class HttpFetcher:
    """Async HTTP helper using httpx when installed, falling back to urllib."""

    def __init__(self, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> None:
        self.timeout = timeout
        self.headers = {
            "User-Agent": DEFAULT_USER_AGENT,
            "Accept": "application/json, application/xml, text/xml, */*;q=0.8",
        }

    async def get_text(self, url: str, params: dict[str, Any] | None = None) -> str:
        try:
            import httpx  # type: ignore[import-not-found]

            async with httpx.AsyncClient(
                timeout=self.timeout,
                headers=self.headers,
                follow_redirects=True,
            ) as client:
                response = await client.get(url, params=params)
                response.raise_for_status()
                return response.text
        except ImportError:
            return await asyncio.to_thread(self._urllib_get_text, url, params)

    async def get_json(self, url: str, params: dict[str, Any] | None = None) -> Any:
        text = await self.get_text(url, params=params)
        return json.loads(text)

    def _urllib_get_text(self, url: str, params: dict[str, Any] | None = None) -> str:
        if params:
            from urllib.parse import urlencode

            query = urlencode(params, doseq=True)
            sep = "&" if "?" in url else "?"
            url = f"{url}{sep}{query}"
        req = urllib.request.Request(url, headers=self.headers)
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            charset = resp.headers.get_content_charset() or "utf-8"
            return resp.read().decode(charset, errors="replace")


class OpportunitySource(ABC):
    """Abstract base class for all public opportunity sources."""

    metadata: SourceMetadata

    def supports_kind(self, kind: str) -> bool:
        if kind == "all":
            return True
        if kind == "extracurricular":
            return any(k in EXTRACURRICULAR_KINDS for k in self.metadata.kinds)
        return kind in self.metadata.kinds

    def cache_key(self, filters: SearchFilters) -> str:
        return f"source:{self.metadata.id}"

    @abstractmethod
    async def fetch(self, fetcher: HttpFetcher, filters: SearchFilters) -> list[Opportunity]:
        """Fetch and normalize opportunities from this source."""


def strip_html(raw: str, max_length: int = 800) -> str:
    """Strip HTML tags and collapse whitespace cleanly."""
    if not raw:
        return ""
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_length:
        return text[: max_length - 1].rstrip() + "…"
    return text


def stable_id(source: str, raw_key: str) -> str:
    digest = hashlib.sha256(f"{source}:{raw_key}".encode("utf-8")).hexdigest()[:12]
    return f"{source}:{digest}"


def is_internship_listing(title: str, tags: list[str] | None = None, description: str = "") -> bool:
    """Heuristic to identify internship / student / trainee listings on general job boards."""
    if INTERNSHIP_KEYWORDS_RE.search(title):
        return True
    if tags and any(INTERNSHIP_KEYWORDS_RE.search(t) for t in tags):
        return True
    if description and re.search(r"\b(?:internship\s+program|summer\s+intern|student\s+intern)\b", description[:400], re.IGNORECASE):
        return True
    return False


def infer_kind_from_text(title: str, text: str = "", default: OpportunityKind = "extracurricular") -> OpportunityKind:
    """Classify an opportunity kind from title and description."""
    combined = f"{title} {text[:400]}".lower()
    if re.search(r"\bhackathon\b|\bbuildathon\b|\bdatathon\b|\bcodejam\b", combined):
        return "hackathon"
    if re.search(r"\binternship\b|\bintern\b|\btraineeship\b|\bwerkstudent\b|\bco-?op\b", combined):
        return "internship"
    if re.search(r"\bfellowship\b|\bfellow\b", combined):
        return "fellowship"
    if re.search(r"\bscholarship\b|\bbursary\b|\btuition\s+grant\b|\berasmus\s+mundus\b", combined):
        return "scholarship"
    if re.search(r"\bresearch\s+(?:program|experience|internship|fellowship|assistant)\b|\breu\b|\bsummer\s+school\b", combined):
        return "research"
    if re.search(r"\bopen[- ]source\b|\bgsoc\b|\boutreachy\b|\blfx\b", combined):
        return "open_source"
    if re.search(r"\bvolunteer(?:ing)?\b|\bsolidarity\s+corps\b|\bcommunity\s+service\b", combined):
        return "volunteering"
    if re.search(r"\bcompetition\b|\bcontest\b|\bolympiad\b|\bchallenge\b|\bprize\b|\bctf\b", combined):
        return "competition"
    if re.search(r"\bconference\b|\bsummit\b|\bsymposium\b|\bforum\b|\bmun\b|\bmodel\s+un\b", combined):
        return "conference"
    return default


def infer_domains_from_text(text: str) -> list[str]:
    """Quick keyword-based domain tagging for raw opportunity listings."""
    lower = text.lower()
    checks: list[tuple[str, str]] = [
        ("software_engineering", r"\b(?:software|backend|frontend|full[- ]?stack|web\s+dev|devops|cloud|mobile|ios|android|systems\s+engineer|sre)\b"),
        ("ai_ml", r"\b(?:machine\s+learning|artificial\s+intelligence|\bai\b|\bml\b|deep\s+learning|llm|nlp|computer\s+vision|pytorch|tensorflow)\b"),
        ("data_science", r"\b(?:data\s+scien|data\s+analy|analytics|sql|statistics|business\s+intelligence|bi\s+intern)\b"),
        ("cybersecurity", r"\b(?:cybersecurity|security|infosec|penetration|ctf|cryptography|appsec)\b"),
        ("hardware_robotics", r"\b(?:hardware|embedded|robotics|fpga|verilog|mechanical|electrical|aerospace|pcb|firmware|autonomous)\b"),
        ("product_design", r"\b(?:product\s+manage|ui/ux|ux\s+design|product\s+design|figma|graphic\s+design|hci)\b"),
        ("finance_quant", r"\b(?:finance|financial|quant|quantitative|trading|investment|banking|consulting|economics|fintech|accounting)\b"),
        ("biotech_health", r"\b(?:biotech|biology|bioinformatics|genomics|healthcare|medical|pharma|life\s+sciences|wet\s+lab|clinical)\b"),
        ("climate_energy", r"\b(?:climate|sustainability|renewable|energy|environment|green\s+tech|carbon|sdg)\b"),
        ("policy_social_impact", r"\b(?:public\s+policy|policy|government|united\s+nations|ngo|non-?profit|social\s+impact|human\s+rights|youth\s+leadership|diplomacy|volunteer)\b"),
        ("research_academia", r"\b(?:research|reu|laboratory|phd|academic|thesis|scientific|fellowship|summer\s+school)\b"),
    ]
    return [domain for domain, pat in checks if re.search(pat, lower)]
