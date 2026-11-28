---
name: opportunity-scanner
description: Search, filter, and rank internships and extracurricular activities (hackathons, fellowships, research programs, competitions, volunteering, scholarships, open-source programs) matched to a user's CV or explicit filters using the bundled opportunity-scanner MCP server. Use whenever the user asks to find internships, fellowships, hackathons, volunteering, competitions, summer research, or extracurriculars based on a resume/CV or criteria.
---

# Opportunity Scanner Skill

Use the `opportunity-scanner` MCP server tools (all backed by free, keyless public APIs and feeds) to discover and rank internships and extracurricular activities.

## Workflow

### Case A: The user provides a CV (file path or pasted resume text)
1. Call `match_opportunities_to_cv` with `cv_path` (for `.pdf`, `.docx`, `.txt`, or `.md` files) or `cv_text`, combined with any explicit user overrides (`kind`, `query`, `location`, `remote_only`, `paid_only`, `requires_sponsorship`, `education_level`, `extra_skills`, `domains`, `custom_rss_urls`, `limit`).
2. If the user wants **both** internships and extracurriculars (`kind="all"`), consider running two focused calls (`kind="internship"` and `kind="extracurricular"`) when `total_matched` is dominated by one category so the user gets a balanced shortlist.
3. Review the returned `profile` summary, `results`, and `source_statuses`.

### Case B: The user provides filters only (no CV)
1. Clarify only if the request is completely open-ended; otherwise translate their request directly into `search_opportunities` parameters:
   - `kind`: `all`, `internship`, `extracurricular`, `hackathon`, `fellowship`, `research`, `competition`, `volunteering`, `open_source`, `scholarship`, or `conference`.
   - `query`, `skills`, `domains`, `location`, `remote_only`, `education_level`, `paid_only`, `requires_sponsorship`, `sources`, `custom_rss_urls`.
2. Call `list_sources` first only if the user asks which sources exist or wants to pick specific ones.

## Presenting Results

Always present results clearly and concisely:
1. **Candidate Profile Snapshot** (when a CV was used): education level, major(s), graduation year, detected domains, and top extracted skills.
2. **Top Ranked Opportunities Table** (group into *Internships* and *Extracurricular Activities* when both are returned):
   - Rank & Match Score (`score`/100)
   - Opportunity Title (clickable link) & Organization
   - Kind & Location / Remote
   - Deadline / Term
   - Why it matches (`matched_skills`, `match_reasons`) and any `missing_skills` or `eligibility_notes`
3. **Source Health Note**: Briefly note how many sources succeeded and mention any source in `source_statuses` that failed or returned an error so results remain transparent.
4. **Next-Step Actions**: Offer to:
   - Save shortlisted items with `save_opportunity`
   - Narrow or broaden filters (e.g., add a university RSS feed via `custom_rss_urls`, toggle `remote_only` or `paid_only`)
   - Highlight the top missing skills to build before applying.
