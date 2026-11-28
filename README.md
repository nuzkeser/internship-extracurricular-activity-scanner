# Opportunity Scanner — Claude Plugin & MCP Server

A **Claude Code plugin** with a bundled **Python FastMCP server** (also directly usable in **Claude Desktop**) that searches, filters, and ranks **internships** and **extracurricular activities** (hackathons, fellowships, research programs, competitions, open-source programs, volunteering, scholarships, and conferences) matched to a **CV** (`PDF`, `DOCX`, `TXT`, `Markdown`) or **stated filters**.

All data sources are **100% free public APIs, JSON feeds, RSS/Atom feeds, and a built-in curated catalog — zero API keys required**.

---

## Features

- **CV-Driven Matching (`parse_cv` & `match_opportunities_to_cv`)**: Parses PDF, DOCX, TXT, or Markdown resumes to extract education level, majors, graduation year, categorized skills, domains, locations, spoken languages, and prior activities, then ranks opportunities `0–100` with matched skills, missing skills, and eligibility notes.
- **Filter-Driven Search (`search_opportunities`)**: Search without a CV using structured filters: `query`, `kind`, `skills`, `domains`, `location`, `remote_only`, `education_level`, `paid_only`, `requires_sponsorship`, `sources`, and `custom_rss_urls`.
- **9 Free Public Sources (No API Keys)**: Concurrent fetching with 15-minute TTL caching, deduplication, and per-source error isolation.
- **Custom RSS/Atom Feeds**: Pass university career boards, local student club feeds, or Google News RSS URLs directly via `custom_rss_urls`.
- **Local Application Tracker**: Save shortlisted opportunities, track statuses (`saved`, `interested`, `preparing`, `applied`, `interviewing`, `accepted`, `rejected`), and export to Markdown or CSV.
- **Full Claude Code Plugin Primitives**: Includes 3 Skills, 3 Slash Commands, 1 Specialized Subagent (`opportunity-scout`), and `.mcp.json` using `${CLAUDE_PLUGIN_ROOT}`.

---

## Free Public Data Sources (No API Keys)

| Source ID | Coverage | Opportunity Kinds | Regions |
| --- | --- | --- | --- |
| `simplify_jobs` | SimplifyJobs GitHub JSON (`Summer2027` / `Summer2026`) | `internship` | US, Canada, Remote |
| `arbeitnow` | Arbeitnow Public Job Board API | `internship` (incl. Werkstudent/trainee) | Europe, Germany, Remote |
| `remotive` | Remotive Remote Jobs API | `internship` | Remote, Global |
| `themuse` | The Muse Public API (`level=Internship`) | `internship` | US, Europe, Remote |
| `jobicy` | Jobicy Remote Jobs API | `internship` | Remote, Global |
| `devpost` | Devpost Public Hackathons JSON | `hackathon`, `competition` | Online, Global |
| `codeforces` | Codeforces Official Contest API | `competition` | Online, Global |
| `rss_feeds` | Opportunities for Youth, Opportunity Desk, Youth Opportunities + `custom_rss_urls` | `fellowship`, `scholarship`, `conference`, `volunteering`, `competition`, `internship`, `research` | Global, Europe, US, Remote |
| `curated_programs` | Built-in catalog of flagship recurring programs (GSoC, Outreachy, LFX, MLH Fellowship, CERN, DAAD RISE, NSF REU, ETH SSR, EPFL, ICPC, Kaggle, iGEM, WorldQuant IQC, UN Volunteers, Erasmus+, MATS, etc.) | All extracurricular & research kinds | Global, Europe, US, Remote |

---

## Quick Setup

### 1. Clone and install Python dependencies

Requires Python 3.10+.

```bash
git clone https://github.com/nuzkeser/internship-extracurricular-activity-scanner.git
cd internship-extracurricular-activity-scanner

python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

*(If you have [`uv`](https://docs.astral.sh/uv/) installed, `scripts/run-mcp.sh` will automatically run via `uv` even without creating `.venv` manually.)*

---

### 2. Use in Claude Code

#### Option A: Load locally with `--plugin-dir`
```bash
claude --plugin-dir /path/to/internship-extracurricular-activity-scanner
```

#### Option B: Install via local/GitHub marketplace
Inside Claude Code:
```text
/plugin marketplace add nuzkeser/internship-extracurricular-activity-scanner
/plugin install opportunity-scanner@opportunity-scanner-marketplace
```

---

### 3. Use in Claude Desktop (Standalone MCP Server)

Add the following to your `claude_desktop_config.json`:
- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Linux**: `~/.config/Claude/claude_desktop_config.json`
- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "opportunity-scanner": {
      "command": "/ABSOLUTE/PATH/TO/internship-extracurricular-activity-scanner/scripts/run-mcp.sh",
      "args": []
    }
  }
}
```

Or invoke the virtualenv Python binary directly:

```json
{
  "mcpServers": {
    "opportunity-scanner": {
      "command": "/ABSOLUTE/PATH/TO/internship-extracurricular-activity-scanner/.venv/bin/python",
      "args": ["-m", "opportunity_scanner.server"],
      "env": {
        "PYTHONPATH": "/ABSOLUTE/PATH/TO/internship-extracurricular-activity-scanner/src"
      }
    }
  }
}
```

---

## Claude Code Commands, Skills & Agent

### Slash Commands
- `/opportunity-scanner:scan-cv <path-to-cv> [filters]` — Parse a CV and rank matching internships & extracurriculars.
- `/opportunity-scanner:search-opportunities [filters]` — Search opportunities using stated filters only (no CV needed).
- `/opportunity-scanner:track [list | export markdown | export csv | update <id> status=<status>]` — View, update, or export tracked opportunities.

### Auto-Triggered Skills
- `opportunity-scanner` — Main CV & filter search workflow.
- `cv-profile-analyzer` — Structured CV extraction + skill-gap strategy recommendations.
- `application-tracker` — Shortlist saving, status management, and Markdown/CSV export.

### Subagent
- `opportunity-scout` — Runs balanced multi-pass scans (internships + extracurriculars), identifies recurring missing skills, and returns an executive shortlist.

---

## MCP Tools Reference

| Tool | Purpose |
| --- | --- |
| `parse_cv(cv_path?, cv_text?)` | Extract structured `CandidateProfile` from PDF, DOCX, TXT, Markdown, or pasted text. |
| `list_sources()` | List all free public opportunity sources and their coverage. |
| `search_opportunities(...)` | Filter & score internships and extracurriculars across public APIs/feeds. |
| `match_opportunities_to_cv(...)` | End-to-end CV parsing + filter overrides + multi-source scanning + 0–100 match scoring. |
| `save_opportunity(...)` | Save or upsert an opportunity into `~/.opportunity-scanner/tracker.json`. |
| `list_tracked_opportunities(status?, kind?)` | List tracked opportunities sorted by match score and deadline. |
| `update_tracked_opportunity(opportunity_id, ...)` | Update application status, notes, deadline, or tags. |
| `export_tracked_opportunities(format?, status?, output_path?)` | Export tracked opportunities to Markdown or CSV. |

### Example Prompts
- *"Scan my resume at `~/Documents/cv.pdf` for summer AI/ML internships in Europe and funded research programs."*
- *"Find remote paid open-source programs and hackathons for a computer science undergraduate who knows Python, React, and Docker."*
- *"Search for climate and public policy fellowships or volunteering opportunities, plus include my university feed `https://example.edu/careers/rss`."*
- *"Save the top 3 matches to my tracker and export a Markdown table to `./applications.md`."*

---

## Project Layout

```text
internship-extracurricular-activity-scanner/
├── .claude-plugin/
│   ├── plugin.json               # Claude Code plugin manifest
│   └── marketplace.json          # Marketplace definition
├── .mcp.json                     # Bundled MCP server configuration
├── scripts/run-mcp.sh            # Portable launcher script
├── skills/                       # Auto-triggered Claude skills
├── commands/                     # Slash commands
├── agents/                       # Opportunity Scout subagent
├── data/curated_programs.json    # Curated global extracurricular & fellowship catalog
├── src/opportunity_scanner/      # Python FastMCP server, CV parser, sources, matcher, tracker
└── tests/                        # Offline unit & integration test suite
```

## Running Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
# or with pytest:
pytest -v
```

## Environment Variables (Optional)

- `OPPORTUNITY_SCANNER_CACHE_DIR` — Override TTL cache directory (default: `~/.cache/opportunity-scanner`).
- `OPPORTUNITY_SCANNER_TRACKER_PATH` — Override tracker JSON path (default: `~/.opportunity-scanner/tracker.json`).

## License

GPL-3.0 — see [LICENSE](LICENSE).
