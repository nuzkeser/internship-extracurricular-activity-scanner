---
description: Scan internships and extracurricular activities matched to a CV file (PDF/DOCX/TXT/MD) with optional filter overrides.
argument-hint: "<path-to-cv> [optional filters, e.g. --remote --location Europe --kind all]"
---

Scan internships and extracurricular activities tailored to the candidate's CV using the `opportunity-scanner` MCP server.

Arguments provided by user: `$ARGUMENTS`

## Instructions
1. Identify the CV file path (or pasted CV text) and any stated filters from `$ARGUMENTS` (such as `kind`, `location`, `remote_only`, `paid_only`, `requires_sponsorship`, `education_level`, `query`, `custom_rss_urls`, or `limit`).
   - If no CV path or text was provided, ask the user for the path to their CV (PDF, DOCX, TXT, or MD) or let them paste it.
2. Run `match_opportunities_to_cv` with the parsed arguments.
   - If the user did not restrict `kind` (i.e. `kind="all"`), also ensure both **internships** and **extracurricular activities** are well-represented (run separate `kind="internship"` and `kind="extracurricular"` passes if needed).
3. Present:
   - A concise **CV Profile Summary** (education, major, graduation year, domains, top skills).
   - Ranked **Internships** and **Extracurricular Activities** tables with match scores (`0–100`), matched skills, missing skills, location/remote status, deadlines, and direct links.
   - A brief note on source statuses (how many free public sources succeeded and any temporary upstream errors).
4. Offer to save selected items to the application tracker (`save_opportunity`) or refine the search filters.
