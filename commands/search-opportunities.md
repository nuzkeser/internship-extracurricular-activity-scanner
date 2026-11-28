---
description: Search internships and extracurricular activities using explicit filters (no CV required).
argument-hint: "[query and filters, e.g. 'machine learning' kind=hackathon remote=true location=Europe]"
---

Search free public internship and extracurricular sources using the `opportunity-scanner` MCP server.

Arguments provided by user: `$ARGUMENTS`

## Instructions
1. Parse `$ARGUMENTS` into structured filters for `search_opportunities`:
   - `query`: topic, role, or keywords
   - `kind`: `all`, `internship`, `extracurricular`, `hackathon`, `fellowship`, `research`, `competition`, `volunteering`, `open_source`, `scholarship`, or `conference`
   - `skills`: list of technical or soft skills
   - `domains`: target fields (e.g. `ai_ml`, `software_engineering`, `hardware_robotics`, `finance_quant`, `biotech_health`, `climate_energy`, `policy_social_impact`, `product_design`, `research_academia`)
   - `location`: city, country, or region (e.g. `Europe`, `United States`, `Germany`, `Turkey`, `Remote`)
   - `remote_only`, `paid_only`, `requires_sponsorship`, `education_level`, `sources`, `custom_rss_urls`, `limit`
2. If `$ARGUMENTS` is empty, call `list_sources` and ask the user what kind of opportunity, skills/domains, and location they want to filter by.
3. Call `search_opportunities` and present a clean ranked table with scores, matched criteria, locations, deadlines, links, and source statuses.
4. Offer to refine filters or save interesting results to the tracker.
