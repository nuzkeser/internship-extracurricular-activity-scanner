---
name: application-tracker
description: Save, organize, update status/notes/deadlines, and export (Markdown or CSV) shortlisted internships and extracurricular activities using the local opportunity-scanner tracker tools.
---

# Application Tracker Skill

Use the `opportunity-scanner` tracker MCP tools to help the user manage shortlisted internships and extracurricular activities.

## Available Tools
- `save_opportunity`: Add or update an opportunity with status (`saved`, `interested`, `preparing`, `applied`, `interviewing`, `accepted`, `rejected`), deadline, location, match score, tags, and notes.
- `list_tracked_opportunities`: List saved opportunities, optionally filtered by `status` or `kind`.
- `update_tracked_opportunity`: Update status, notes, deadline, or tags for an existing tracked `opportunity_id`.
- `export_tracked_opportunities`: Export the tracker as a Markdown table (`format="markdown"`) or CSV (`format="csv"`), optionally saving directly to `output_path`.

## Guidelines
- When the user says "save #1 and #3" after a scan, call `save_opportunity` for each selected result using its exact `id`, `title`, `organization`, `kind`, `url`, `source`, `deadline`, `locations`, and `score`.
- When listing tracked items, highlight upcoming deadlines first and group by status if there are more than 10 items.
