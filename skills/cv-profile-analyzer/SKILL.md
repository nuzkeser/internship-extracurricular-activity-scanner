---
name: cv-profile-analyzer
description: Parse and analyze a candidate's CV/resume (PDF, DOCX, TXT, or Markdown) to extract structured skills, education level, domains, prior extracurriculars, and recommend strategic internships or extracurricular activities to close skill gaps.
---

# CV Profile Analyzer Skill

Use `parse_cv` from the `opportunity-scanner` MCP server to convert a resume into a structured `CandidateProfile`, then perform a gap and strategy analysis.

## Steps
1. Call `parse_cv(cv_path=...)` or `parse_cv(cv_text=...)`.
2. Summarize what the parser extracted:
   - Education level, major(s), graduation year, experience level
   - Skills grouped by category (`skills_by_category`)
   - Primary domains (`domains`) and prior activities (`prior_activities`)
   - Suggested search queries (`suggested_queries`)
3. Identify **profile gaps** and recommend concrete extracurricular categories that strengthen the CV:
   - Strong coursework but no production projects -> Open-source programs (`open_source`) & hackathons (`hackathon`)
   - Looking for graduate school or R&D internships -> Research programs (`research`) & competitions (`competition`)
   - Strong technical depth but low leadership/impact signals -> Volunteering (`volunteering`), fellowships (`fellowship`), or campus leadership (`extracurricular`)
4. Offer to immediately run `match_opportunities_to_cv` with targeted filters based on the analysis.
