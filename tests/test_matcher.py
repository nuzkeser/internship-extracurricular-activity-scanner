"""Tests for deduplication, hard filtering, region matching, and CV-to-opportunity scoring."""

from __future__ import annotations

import unittest

from opportunity_scanner.cv_parser import parse_cv_text
from opportunity_scanner.matcher import deduplicate_opportunities, filter_and_score_opportunities
from opportunity_scanner.models import Opportunity, SearchFilters


def _make_sample_opps() -> list[Opportunity]:
    return [
        Opportunity(
            id="s1",
            title="Machine Learning & PyTorch Intern",
            organization="EuroAI",
            kind="internship",
            source="arbeitnow",
            url="https://euroai.example/jobs/ml-intern",
            description="Work on Python, PyTorch, LLMs, and Kubernetes deployments in Berlin.",
            locations=["Berlin, Germany"],
            remote=False,
            tags=["Python", "PyTorch", "Machine Learning"],
            domains=["ai_ml", "software_engineering"],
            education_levels=["undergraduate", "masters"],
            paid=True,
            sponsorship="Offers Sponsorship",
            posted_at="2026-11-26",
        ),
        Opportunity(
            id="s2",
            title="US Defense Intern",
            organization="GovTech",
            kind="internship",
            source="simplify_jobs",
            url="https://govtech.example/jobs/intern",
            description="Python backend systems.",
            locations=["Virginia, United States"],
            remote=False,
            tags=["Python"],
            domains=["software_engineering"],
            education_levels=["undergraduate"],
            paid=True,
            sponsorship="Does NOT offer Sponsorship",
        ),
        Opportunity(
            id="s3",
            title="Global AI Hackathon",
            organization="Devpost",
            kind="hackathon",
            source="devpost",
            url="https://aihack.devpost.com/",
            description="Build LLM agents with Python and React online.",
            locations=["Remote"],
            remote=True,
            tags=["Hackathon", "LLMs", "Python", "React"],
            domains=["ai_ml", "software_engineering"],
            education_levels=["any"],
            paid=False,
        ),
        Opportunity(
            id="s4",
            title="PhD Synthetic Biology Fellowship",
            organization="BioLab",
            kind="fellowship",
            source="rss_feeds",
            url="https://biolab.example/fellowship",
            description="Wet lab CRISPR research in Boston.",
            locations=["Boston, United States"],
            remote=False,
            tags=["Wet Lab", "Bioinformatics"],
            domains=["biotech_health", "research_academia"],
            education_levels=["phd"],
            paid=True,
        ),
    ]


class TestMatcher(unittest.TestCase):
    def test_deduplication_prefers_richer_record(self) -> None:
        sparse = Opportunity(
            id="a",
            title="ML Intern",
            organization="EuroAI",
            kind="internship",
            source="src1",
            url="https://www.euroai.example/jobs/ml-intern/",
            description="Short",
        )
        rich = Opportunity(
            id="b",
            title="ML Intern",
            organization="EuroAI",
            kind="internship",
            source="src2",
            url="https://euroai.example/jobs/ml-intern",
            description="Detailed description with requirements, mentorship, and stipend.",
            tags=["Python", "PyTorch"],
            deadline="2027-01-15",
        )
        deduped = deduplicate_opportunities([sparse, rich])
        self.assertEqual(len(deduped), 1)
        self.assertEqual(deduped[0].id, "b")

    def test_hard_filters_kind_remote_paid_sponsorship_education_location(self) -> None:
        opps = _make_sample_opps()

        # Remote only -> only Global AI Hackathon
        remote_res = filter_and_score_opportunities(opps, SearchFilters(remote_only=True))
        self.assertEqual([r.opportunity.id for r in remote_res], ["s3"])

        # Paid + requires sponsorship -> excludes s2 (no sponsorship) and s3 (unpaid)
        paid_spons = filter_and_score_opportunities(
            opps, SearchFilters(paid_only=True, requires_sponsorship=True)
        )
        ids = [r.opportunity.id for r in paid_spons]
        self.assertIn("s1", ids)
        self.assertNotIn("s2", ids)
        self.assertNotIn("s3", ids)

        # Region expansion: Europe matches Berlin, Germany + Global/Remote
        eu_res = filter_and_score_opportunities(opps, SearchFilters(location="Europe"))
        eu_ids = [r.opportunity.id for r in eu_res]
        self.assertIn("s1", eu_ids)
        self.assertIn("s3", eu_ids)
        self.assertNotIn("s2", eu_ids)

        # Education level: undergraduate excludes PhD-only s4
        ug_res = filter_and_score_opportunities(opps, SearchFilters(education_level="undergraduate"))
        ug_ids = [r.opportunity.id for r in ug_res]
        self.assertNotIn("s4", ug_ids)

        # Extracurricular kind filter excludes internships
        ec_res = filter_and_score_opportunities(opps, SearchFilters(kind="extracurricular"))
        self.assertTrue(all(r.opportunity.kind != "internship" for r in ec_res))

    def test_cv_scoring_ranks_best_fit_highest_and_reports_missing_skills(self) -> None:
        profile = parse_cv_text(
            """
            Sam Student
            B.Sc. Computer Science, Expected 2027, Berlin, Germany
            Skills: Python, PyTorch, Machine Learning, LLMs, React
            """
        )
        opps = _make_sample_opps()
        results = filter_and_score_opportunities(
            opps,
            SearchFilters(kind="all", education_level="undergraduate"),
            profile=profile,
        )
        self.assertGreaterEqual(len(results), 2)
        top = results[0]
        self.assertIn(top.opportunity.id, {"s1", "s3"})
        self.assertGreater(top.score, 60.0)
        self.assertIn("Python", top.matched_skills)

        # Check s1 detects Kubernetes as a missing skill relative to the CV
        s1_res = next(r for r in results if r.opportunity.id == "s1")
        self.assertIn("Kubernetes", s1_res.missing_skills)
        self.assertIn("PyTorch", s1_res.matched_skills)


if __name__ == "__main__":
    unittest.main()
