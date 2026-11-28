"""Tests for the local JSON application tracker and Markdown/CSV exports."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from opportunity_scanner.tracker import OpportunityTracker


class TestTracker(unittest.TestCase):
    def test_save_upsert_update_list_export_remove(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tracker = OpportunityTracker(store_path=Path(tmp) / "tracker.json")

            rec1 = tracker.save(
                title="Google Summer of Code",
                organization="Google Open Source",
                kind="open_source",
                url="https://summerofcode.withgoogle.com/",
                match_score=91.5,
                deadline="2027-04-01",
                location="Remote",
                notes="Check CNCF and PyTorch orgs",
                opportunity_id="curated:gsoc",
            )
            self.assertEqual(rec1.id, "curated:gsoc")

            # Upsert same URL updates existing record instead of duplicating
            rec1_updated = tracker.save(
                title="Google Summer of Code",
                organization="Google Open Source",
                kind="open_source",
                url="https://summerofcode.withgoogle.com",
                status="preparing",
                notes="Drafting proposal",
            )
            self.assertEqual(rec1_updated.id, "curated:gsoc")
            self.assertEqual(len(tracker.list()), 1)
            self.assertEqual(tracker.list()[0].status, "preparing")

            tracker.save(
                title="CERN Summer Student",
                organization="CERN",
                kind="research",
                url="https://careers.cern/students",
                status="saved",
                match_score=85.0,
                opportunity_id="curated:cern",
            )

            self.assertEqual(len(tracker.list(status="preparing")), 1)
            self.assertEqual(len(tracker.list(kind="research")), 1)

            updated = tracker.update("curated:cern", status="applied", notes="Submitted 2 references")
            self.assertEqual(updated.status, "applied")

            md = tracker.export(fmt="markdown")
            self.assertIn("Google Summer of Code", md)
            self.assertIn("`applied`", md)

            csv_out = tracker.export(fmt="csv")
            self.assertIn("CERN Summer Student", csv_out)
            self.assertIn("curated:gsoc", csv_out)

            self.assertTrue(tracker.remove("curated:cern"))
            self.assertEqual(len(tracker.list()), 1)


if __name__ == "__main__":
    unittest.main()
