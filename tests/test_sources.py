"""Offline unit tests for all free public opportunity source adapters and orchestrator."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from typing import Any

from opportunity_scanner.cache import TTLCache
from opportunity_scanner.models import SearchFilters
from opportunity_scanner.sources import fetch_from_sources
from opportunity_scanner.sources.arbeitnow import ArbeitnowSource
from opportunity_scanner.sources.base import HttpFetcher
from opportunity_scanner.sources.codeforces import CodeforcesSource
from opportunity_scanner.sources.curated_programs import CuratedProgramsSource
from opportunity_scanner.sources.devpost import DevpostSource
from opportunity_scanner.sources.jobicy import JobicySource
from opportunity_scanner.sources.remotive import RemotiveSource
from opportunity_scanner.sources.rss_feeds import PublicRSSSource
from opportunity_scanner.sources.simplify_jobs import SimplifyJobsSource
from opportunity_scanner.sources.themuse import TheMuseSource


class FakeFetcher(HttpFetcher):
    """Deterministic offline fetcher returning fixture payloads by URL substring."""

    def __init__(self, responses: dict[str, Any], fail_urls: set[str] | None = None) -> None:
        super().__init__()
        self.responses = responses
        self.fail_urls = fail_urls or set()
        self.calls: list[str] = []

    async def get_text(self, url: str, params: dict[str, Any] | None = None) -> str:
        self.calls.append(url)
        for bad in self.fail_urls:
            if bad in url:
                raise RuntimeError(f"Simulated timeout for {url}")
        for key, value in self.responses.items():
            if key in url:
                if isinstance(value, str):
                    return value
                import json

                return json.dumps(value)
        raise RuntimeError(f"Unexpected URL in FakeFetcher: {url}")


class TestSources(unittest.IsolatedAsyncioTestCase):
    def test_simplify_jobs_parser(self) -> None:
        payload = [
            {
                "id": "1",
                "company_name": "Acme AI",
                "title": "Machine Learning Intern",
                "locations": ["San Francisco, CA", "Remote"],
                "url": "https://acme.ai/jobs/ml-intern",
                "active": True,
                "is_visible": True,
                "terms": ["Summer 2027"],
                "degrees": ["Bachelor's", "Master's"],
                "category": "AI/ML/Data",
                "sponsorship": "Offers Sponsorship",
                "date_posted": 1795000000,
            },
            {
                "id": "2",
                "company_name": "Closed Co",
                "title": "Old Intern",
                "locations": ["NYC"],
                "url": "https://closed.example/intern",
                "active": False,
            },
        ]
        opps = SimplifyJobsSource.parse_payload(payload)
        self.assertEqual(len(opps), 1)
        self.assertEqual(opps[0].organization, "Acme AI")
        self.assertTrue(opps[0].remote)
        self.assertEqual(opps[0].sponsorship, "Offers Sponsorship")
        self.assertIn("ai_ml", opps[0].domains)
        self.assertIn("undergraduate", opps[0].education_levels)

    def test_arbeitnow_parser_filters_non_internships(self) -> None:
        payload = [
            {
                "slug": "werkstudent-python",
                "company_name": "Berlin Labs",
                "title": "Werkstudent Backend Python Developer",
                "description": "<p>Join our team building FastAPI services.</p>",
                "remote": True,
                "url": "https://arbeitnow.com/jobs/werkstudent-python",
                "tags": ["Python", "Working Student"],
                "job_types": ["Part time"],
                "location": "Berlin, Germany",
                "created_at": 1795000000,
            },
            {
                "slug": "vp-engineering",
                "company_name": "BigCorp",
                "title": "VP of Engineering",
                "description": "<p>15 years experience required.</p>",
                "remote": False,
                "url": "https://arbeitnow.com/jobs/vp",
                "tags": ["Management"],
                "location": "Munich",
            },
        ]
        opps = ArbeitnowSource.parse_payload(payload)
        self.assertEqual(len(opps), 1)
        self.assertEqual(opps[0].organization, "Berlin Labs")
        self.assertTrue(opps[0].remote)

    def test_remotive_themuse_jobicy_parsers(self) -> None:
        rem = RemotiveSource.parse_payload(
            [
                {
                    "id": 10,
                    "title": "Software Engineering Intern",
                    "company_name": "Cloudify",
                    "url": "https://remotive.com/jobs/10",
                    "category": "Software Development",
                    "tags": ["React", "TypeScript"],
                    "candidate_required_location": "Worldwide",
                    "salary": "$30/hr",
                    "publication_date": "2026-11-20T10:00:00",
                    "description": "<p>Build React apps.</p>",
                }
            ]
        )
        self.assertEqual(len(rem), 1)
        self.assertTrue(rem[0].paid)

        muse = TheMuseSource.parse_payload(
            [
                {
                    "id": 99,
                    "name": "Data Science Summer Intern",
                    "company": {"name": "BioHealth"},
                    "refs": {"landing_page": "https://themuse.com/jobs/99"},
                    "locations": [{"name": "Boston, MA"}],
                    "categories": [{"name": "Data Science"}],
                    "contents": "<p>Python and SQL analytics internship.</p>",
                    "publication_date": "2026-11-22T00:00:00Z",
                }
            ]
        )
        self.assertEqual(len(muse), 1)
        self.assertIn("data_science", muse[0].domains)

        jobicy = JobicySource.parse_payload(
            [
                {
                    "id": 42,
                    "jobTitle": "Frontend Developer Intern",
                    "companyName": "DesignFlow",
                    "url": "https://jobicy.com/jobs/42",
                    "jobIndustry": ["Engineering"],
                    "jobType": ["Internship"],
                    "jobGeo": "Europe",
                    "jobExcerpt": "React & Figma remote internship.",
                    "pubDate": "2026-11-25 12:00:00",
                }
            ]
        )
        self.assertEqual(len(jobicy), 1)
        self.assertTrue(jobicy[0].remote)

    def test_devpost_and_codeforces_parsers(self) -> None:
        hacks = DevpostSource.parse_payload(
            [
                {
                    "id": 777,
                    "title": "Global AI Agents Hackathon",
                    "url": "https://ai-agents.devpost.com/",
                    "organization_name": "OpenBuilders",
                    "displayed_location": {"location": "Online"},
                    "themes": [{"name": "Machine Learning/AI"}, {"name": "Social Good"}],
                    "prize_amount": "$25,000",
                    "submission_period_dates": "Dec 01 - Dec 15, 2026",
                }
            ]
        )
        self.assertEqual(len(hacks), 1)
        self.assertEqual(hacks[0].kind, "hackathon")
        self.assertTrue(hacks[0].remote)
        self.assertIn("ai_ml", hacks[0].domains)

        contests = CodeforcesSource.parse_payload(
            [
                {"id": 2001, "name": "Codeforces Round 999 (Div. 2)", "phase": "BEFORE", "startTimeSeconds": 1800000000, "durationSeconds": 7200},
                {"id": 1999, "name": "Past Round", "phase": "FINISHED", "startTimeSeconds": 1700000000, "durationSeconds": 7200},
            ]
        )
        self.assertEqual(len(contests), 1)
        self.assertEqual(contests[0].kind, "competition")
        self.assertIn("codeforces.com/contest/2001", contests[0].url)

    def test_rss_and_atom_parser(self) -> None:
        rss_xml = """<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0"><channel><title>Youth Feed</title>
          <item>
            <title>Fully Funded European Climate Leadership Fellowship 2027</title>
            <link>https://example.org/climate-fellowship</link>
            <description><![CDATA[<p>Open to undergraduate and masters students across Europe.</p>]]></description>
            <category>Fellowships</category>
            <pubDate>Fri, 27 Nov 2026 10:00:00 +0000</pubDate>
          </item>
        </channel></rss>"""
        rss_opps = PublicRSSSource.parse_feed_xml(rss_xml, feed_name="Youth Feed")
        self.assertEqual(len(rss_opps), 1)
        self.assertEqual(rss_opps[0].kind, "fellowship")
        self.assertTrue(rss_opps[0].paid)
        self.assertIn("climate_energy", rss_opps[0].domains)

        atom_xml = """<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <title>Open Source Security Volunteer Program</title>
            <link href="https://example.org/oss-volunteer" />
            <summary>Remote volunteering opportunity for cybersecurity students.</summary>
            <category term="Volunteering" />
            <updated>2026-11-26T00:00:00Z</updated>
          </entry>
        </feed>"""
        atom_opps = PublicRSSSource.parse_feed_xml(atom_xml, feed_name="Atom Feed")
        self.assertEqual(len(atom_opps), 1)
        self.assertEqual(atom_opps[0].kind, "open_source")
        self.assertTrue(atom_opps[0].remote)

    async def test_curated_programs_and_fetch_orchestrator_with_cache_and_isolation(self) -> None:
        curated = CuratedProgramsSource()
        programs = await curated.fetch(HttpFetcher(), SearchFilters())
        self.assertGreaterEqual(len(programs), 20)

        with tempfile.TemporaryDirectory() as tmp:
            cache = TTLCache(cache_dir=Path(tmp))
            fetcher = FakeFetcher(
                responses={
                    "codeforces.com": {
                        "status": "OK",
                        "result": [
                            {"id": 2050, "name": "Codeforces Global Round", "phase": "BEFORE", "startTimeSeconds": 1800000000, "durationSeconds": 7200}
                        ],
                    }
                },
                fail_urls={"devpost.com"},
            )
            registry = {
                "codeforces": CodeforcesSource(),
                "devpost": DevpostSource(),
                "curated_programs": CuratedProgramsSource(),
            }
            filters = SearchFilters(kind="extracurricular")
            opps, statuses = await fetch_from_sources(filters, registry=registry, fetcher=fetcher, cache=cache)
            status_map = {s.source: s for s in statuses}
            self.assertTrue(status_map["codeforces"].ok)
            self.assertFalse(status_map["devpost"].ok)
            self.assertTrue(status_map["curated_programs"].ok)
            self.assertGreater(len(opps), 10)

            # Second fetch should hit TTL cache for codeforces
            _, statuses_2 = await fetch_from_sources(filters, registry=registry, fetcher=fetcher, cache=cache)
            status_map_2 = {s.source: s for s in statuses_2}
            self.assertTrue(status_map_2["codeforces"].from_cache)


if __name__ == "__main__":
    unittest.main()
