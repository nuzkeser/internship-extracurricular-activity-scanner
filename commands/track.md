---
description: View, update, or export your tracked internships and extracurricular activities.
argument-hint: "[list | export markdown | export csv | update <id> status=<status>]"
---

Manage the user's saved internships and extracurricular activities using the `opportunity-scanner` tracker MCP tools.

Arguments provided by user: `$ARGUMENTS`

## Instructions
1. Interpret `$ARGUMENTS`:
   - Empty or `list`: call `list_tracked_opportunities` and display a clean summary table ordered by match score and upcoming deadline.
   - `export markdown` / `export csv` (optionally with an output path): call `export_tracked_opportunities` with the requested format and optional `output_path`.
   - `update ...`: call `update_tracked_opportunity` with the specified `opportunity_id`, `status`, `notes`, `deadline`, or `tags`.
   - `add` / `save ...`: call `save_opportunity` with the provided details.
2. Summarize the action taken and display the current tracker count and file location.
