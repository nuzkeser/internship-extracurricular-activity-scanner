"""Tests for CV/resume extraction and structured CandidateProfile parsing."""

from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

from opportunity_scanner.cv_parser import parse_cv, parse_cv_text

SAMPLE_CS_CV = """
Ada Lovelace
ada.lovelace@example.edu | Istanbul, Turkey | github.com/adalovelace

EDUCATION
B.Sc. in Computer Science, Middle East Technical University
Expected Graduation: June 2027

TECHNICAL SKILLS
Languages: Python, C++, TypeScript, SQL
Frameworks & Tools: PyTorch, React, FastAPI, Docker, Linux, Git, AWS
Areas: Machine Learning, Deep Learning, LLMs, NLP, Data Analysis

EXPERIENCE & ACTIVITIES
- Undergraduate Research Assistant, AI Lab (2025 - Present)
- Team Lead, University Robotics & Hackathon Club (MLH Hackathon Winner)
- Teaching Assistant for Data Structures
- Spoken Languages: English, Turkish, German
"""

SAMPLE_POLICY_BIO_CV = """
Elena Rostova
elena@climate-uni.org | Berlin, Germany

EDUCATION
Master of Science in Environmental Science & Public Policy (2025 - 2027)

SKILLS & EXPERIENCE
- Policy Analysis, Climate Sustainability, Grant Writing, Academic Writing, R programming
- Volunteer Coordinator at Local Sustainability NGO
- Model United Nations Delegate & Public Speaking
- Languages: English, German, French
"""


class TestCVParser(unittest.TestCase):
    def test_parse_cs_cv_text(self) -> None:
        profile = parse_cv_text(SAMPLE_CS_CV)
        self.assertEqual(profile.name, "Ada Lovelace")
        self.assertEqual(profile.email, "ada.lovelace@example.edu")
        self.assertEqual(profile.education_level, "undergraduate")
        self.assertEqual(profile.graduation_year, 2027)
        self.assertIn("Computer Science", profile.majors)
        self.assertEqual(profile.experience_level, "student")
        for expected in ("Python", "C++", "TypeScript", "PyTorch", "React", "Docker", "Machine Learning", "LLMs"):
            self.assertIn(expected, profile.skills)
        self.assertIn("ai_ml", profile.domains)
        self.assertIn("software_engineering", profile.domains)
        self.assertIn("Istanbul", profile.locations)
        self.assertIn("Turkey", profile.locations)
        self.assertIn("English", profile.spoken_languages)
        self.assertIn("German", profile.spoken_languages)
        self.assertIn("Hackathons", profile.prior_activities)
        self.assertIn("Academic Research", profile.prior_activities)
        self.assertTrue(len(profile.suggested_queries) >= 1)

    def test_parse_non_cs_cv_text(self) -> None:
        profile = parse_cv_text(SAMPLE_POLICY_BIO_CV)
        self.assertEqual(profile.education_level, "masters")
        self.assertEqual(profile.graduation_year, 2027)
        self.assertIn("Environmental Science", profile.majors)
        self.assertIn("Policy & Research", profile.skills)
        self.assertIn("Climate/Sustainability", profile.skills)
        self.assertIn("policy_social_impact", profile.domains)
        self.assertIn("climate_energy", profile.domains)
        self.assertIn("Berlin", profile.locations)
        self.assertIn("Debate / Model UN", profile.prior_activities)
        self.assertIn("Volunteering", profile.prior_activities)

    def test_parse_markdown_and_docx_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            md_path = Path(tmp) / "resume.md"
            md_path.write_text(SAMPLE_CS_CV, encoding="utf-8")
            md_profile = parse_cv(cv_path=str(md_path))
            self.assertEqual(md_profile.name, "Ada Lovelace")
            self.assertIn("Python", md_profile.skills)

            # Build a minimal valid DOCX zip container (tests XML fallback cleanly too)
            docx_path = Path(tmp) / "resume.docx"
            doc_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                "<w:body>"
                "<w:p><w:r><w:t>Grace Hopper</w:t></w:r></w:p>"
                "<w:p><w:r><w:t>PhD in Computer Science, 2028. Skills: Rust, Kubernetes, Cybersecurity.</w:t></w:r></w:p>"
                "</w:body></w:document>"
            )
            with zipfile.ZipFile(docx_path, "w") as zf:
                zf.writestr("word/document.xml", doc_xml)

            docx_profile = parse_cv(cv_path=str(docx_path))
            self.assertEqual(docx_profile.name, "Grace Hopper")
            self.assertEqual(docx_profile.education_level, "phd")
            self.assertIn("Rust", docx_profile.skills)
            self.assertIn("Kubernetes", docx_profile.skills)
            self.assertIn("Cybersecurity", docx_profile.skills)

    def test_invalid_inputs(self) -> None:
        with self.assertRaises(ValueError):
            parse_cv(cv_path=None, cv_text="   ")
        with self.assertRaises(FileNotFoundError):
            parse_cv(cv_path="/nonexistent/path/to/cv.pdf")


if __name__ == "__main__":
    unittest.main()
