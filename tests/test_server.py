"""End-to-end service tests and Claude Code plugin structure validation."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from opportunity_scanner.cache import TTLCache
from opportunity_scanner.server import (
    svc_export_tracked_opportunities,
    svc_list_sources,
    svc_list_tracked_opportunities,
    svc_match_opportunities_to_cv,
    svc_parse_cv,
    svc_save_opportunity,
    svc_search_opportunities,
    svc_update_tracked_opportunity,
)
from opportunity_scanner.sources.curated_programs import CuratedProgramsSource
from opportunity_scanner.tracker import OpportunityTracker

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestServerAndPluginManifest(unittest.IsolatedAsyncioTestCase):
    def test_claude_plugin_manifests_and_structure(self) -> None:
        plugin_json = json.loads((REPO_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(plugin_json["name"], "opportunity-scanner")
        self.assertIn("version", plugin_json)
        self.assertIn("description", plugin_json)
        self.assertIsInstance(plugin_json["repository"], str)

        marketplace_json = json.loads((REPO_ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(marketplace_json["plugins"][0]["name"], "opportunity-scanner")

        mcp_json = json.loads((REPO_ROOT / ".mcp.json").read_text(encoding="utf-8"))
        server_cfg = mcp_json["mcpServers"]["opportunity-scanner"]
        self.assertIn("${CLAUDE_PLUGIN_ROOT}", server_cfg["command"])

        launcher = REPO_ROOT / "scripts" / "run-mcp.sh"
        self.assertTrue(launcher.exists())
        self.assertTrue(os.access(launcher, os.X_OK), "scripts/run-mcp.sh must be executable")

        # Validate frontmatter in all skills, commands, and agents
        for skill_file in (REPO_ROOT / "skills").glob("*/SKILL.md"):
            content = skill_file.read_text(encoding="utf-8")
            self.assertTrue(content.startswith("---\n"), f"Missing YAML frontmatter in {skill_file}")
            self.assertIn("name:", content)
            self.assertIn("description:", content)

        for cmd_file in (REPO_ROOT / "commands").glob("*.md"):
            content = cmd_file.read_text(encoding="utf-8")
            self.assertTrue(content.startswith("---\n"), f"Missing YAML frontmatter in {cmd_file}")
            self.assertIn("description:", content)

        for agent_file in (REPO_ROOT / "agents").glob("*.md"):
            content = agent_file.read_text(encoding="utf-8")
            self.assertTrue(content.startswith("---\n"), f"Missing YAML frontmatter in {agent_file}")
            self.assertIn("name:", content)
            self.assertIn("description:", content)

    def test_list_sources_and_parse_cv_service(self) -> None:
        sources_resp = svc_list_sources()
        self.assertGreaterEqual(sources_resp["total"], 9)
        for src in sources_resp["sources"]:
            self.assertFalse(src["requires_api_key"])

        profile = svc_parse_cv(
            cv_text="Deniz Kaya\nB.Sc. Computer Engineering 2027\nSkills: Python, Rust, Docker, PyTorch, Linux"
        )
        self.assertEqual(profile["name"], "Deniz Kaya")
        self.assertIn("Python", profile["skills"])
        self.assertIn("Rust", profile["skills"])

    async def test_search_and_cv_match_services_offline(self) -> None:
        registry = {"curated_programs": CuratedProgramsSource()}
        with tempfile.TemporaryDirectory() as tmp:
            cache = TTLCache(cache_dir=Path(tmp))

            search_resp = await svc_search_opportunities(
                kind="open_source",
                skills=["Python", "Linux"],
                remote_only=True,
                paid_only=True,
                registry=registry,
                cache=cache,
            )
            self.assertGreaterEqual(search_resp["total_matched"], 2)
            titles = [r["opportunity"]["title"] for r in search_resp["results"]]
            self.assertTrue(any("Summer of Code" in t for t in titles))

            cv_resp = await svc_match_opportunities_to_cv(
                cv_text=(
                    "Alex Turing\nUndergraduate Computer Science 2027, Europe\n"
                    "Skills: Python, C++, PyTorch, Machine Learning, Research, Academic Writing"
                ),
                kind="research",
                location="Europe",
                registry=registry,
                cache=cache,
            )
            self.assertIsNotNone(cv_resp["profile"])
            self.assertGreaterEqual(cv_resp["total_matched"], 2)
            self.assertGreater(cv_resp["results"][0]["score"], 50.0)

    def test_tracker_service_workflow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            trk = OpportunityTracker(store_path=Path(tmp) / "tracker.json")
            saved = svc_save_opportunity(
                title="MLH Fellowship",
                organization="MLH",
                kind="fellowship",
                url="https://fellowship.mlh.io/",
                match_score=88.0,
                opportunity_id="curated:mlh",
                tracker=trk,
            )
            self.assertEqual(saved["saved"]["id"], "curated:mlh")

            listed = svc_list_tracked_opportunities(tracker=trk)
            self.assertEqual(listed["total"], 1)

            svc_update_tracked_opportunity("curated:mlh", status="applied", tracker=trk)
            out_md = Path(tmp) / "shortlist.md"
            exported = svc_export_tracked_opportunities(
                format="markdown",
                output_path=str(out_md),
                tracker=trk,
            )
            self.assertTrue(out_md.exists())
            self.assertIn("MLH Fellowship", exported["content"])

    async def test_mcp_server_instantiation_and_tools(self) -> None:
        try:
            import mcp  # noqa: F401
        except ImportError:
            self.skipTest("mcp package not installed in this Python interpreter")

        from opportunity_scanner.server import create_mcp_server

        server = create_mcp_server()
        self.assertEqual(server.name, "opportunity-scanner")
        tools = await server.list_tools()
        tool_names = {t.name for t in tools}
        expected_tools = {
            "parse_cv",
            "list_sources",
            "search_opportunities",
            "match_opportunities_to_cv",
            "save_opportunity",
            "list_tracked_opportunities",
            "update_tracked_opportunity",
            "export_tracked_opportunities",
        }
        self.assertTrue(expected_tools.issubset(tool_names), f"Missing tools: {expected_tools - tool_names}")

        resources = await server.list_resources()
        resource_uris = {str(r.uri) for r in resources}
        self.assertIn("scanner://sources", resource_uris)
        self.assertIn("scanner://curated-programs", resource_uris)


if __name__ == "__main__":
    unittest.main()
