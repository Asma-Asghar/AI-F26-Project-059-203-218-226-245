"""Focused tests for report validation, matching, and persistent storage."""

import json
from datetime import date
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from agent import FindMateAgent
from config import REPORT_FIELDS
from matcher import date_similarity, jaccard_similarity, rank_matches, score_reports
from storage import CSVStorage, DuplicateReportError, StorageError
from ui.components.cards import card
from ui.app import (
    FindMateApp,
    analytics_summary,
    canonical_category,
    canonical_location,
    weekly_report_counts,
)
from validators import ValidationError, validate_report


def report(**updates):
    base = {
        "name": "Blue notebook",
        "category": "Books & Stationery",
        "description": "A5 ruled notebook with astronomy sticker",
        "color": "Blue",
        "location": "Central library second floor",
        "date": "2026-09-10",
        "contact": "",
        "image": "",
    }
    return {**base, **updates}


class ValidationTests(unittest.TestCase):
    def test_valid_report_normalizes_spacing(self):
        cleaned = validate_report(report(name="  Blue   notebook "))
        self.assertEqual(cleaned["name"], "Blue notebook")
        self.assertEqual(cleaned["category"], "Books & Stationery")

    def test_missing_field_is_rejected(self):
        with self.assertRaisesRegex(ValidationError, "(?i)name"):
            validate_report(report(name=""))

    def test_incorrect_and_future_dates_are_rejected(self):
        with self.assertRaisesRegex(ValidationError, "YYYY-MM-DD"):
            validate_report(report(date="09/10/2026"))
        with self.assertRaisesRegex(ValidationError, "future"):
            validate_report(report(date="2999-01-01"))


class MatchingTests(unittest.TestCase):
    def test_exact_and_partial_matches_are_scored_and_explained(self):
        lost = report()
        exact = report(id="found-1", status="open")
        exact_result = score_reports(lost, exact)
        self.assertEqual(exact_result["score"], 100)
        self.assertEqual(set(exact_result["factors"]), {"name", "description", "category", "location", "color", "date"})
        partial = report(id="found-2", name="Ruled notebook", description="Blue notebook with astronomy sticker",
                         location="Central library", date="2026-09-12")
        partial_result = score_reports(lost, partial)
        self.assertGreater(partial_result["score"], 70)
        self.assertLess(partial_result["score"], 100)
        self.assertEqual(jaccard_similarity("blue notebook", "blue notebook"), 1)

    def test_incompatible_and_resolved_reports_are_excluded(self):
        lost = report()
        found = [
            report(id="wrong-category", category="Electronics", status="open"),
            report(id="resolved", status="resolved"),
        ]
        self.assertEqual(rank_matches(lost, found, threshold=0), [])
        self.assertEqual(rank_matches({**lost, "status": "resolved"}, [report(status="open")], 0), [])

    def test_no_match_threshold_and_date_decay(self):
        lost = report()
        found = report(id="found-1", name="Umbrella", description="Green umbrella",
                       color="Green", location="Sports field", date="2026-10-10")
        self.assertEqual(rank_matches(lost, [found], threshold=85), [])
        self.assertEqual(date_similarity("2026-09-10", "2026-09-10"), 1)
        self.assertEqual(date_similarity("2026-09-10", "2026-10-10"), 0)

    def test_weekly_chart_counts_missing_days_as_zero(self):
        counts = weekly_report_counts(
            [{"date": "2026-12-10"}, {"date": "2026-12-10"}, {"date": "invalid"}],
            [date(2026, 12, 9), date(2026, 12, 10), date(2026, 12, 11)],
        )
        self.assertEqual(counts, [0, 2, 0])
        self.assertEqual(weekly_report_counts([], [date(2026, 12, 10)]), [0])


class AnalyticsTests(unittest.TestCase):
    def test_empty_weekly_window_has_zero_for_every_day(self):
        days = [date(2026, 12, day) for day in range(18, 25)]
        self.assertEqual(weekly_report_counts([], days), [0] * 7)

    def test_resolution_rate_uses_unique_resolved_lost_reports(self):
        lost = [
            {**report(id="lost-1"), "status": "resolved"},
            {**report(id="lost-2"), "status": "open"},
            {**report(id="lost-3"), "status": "resolved"},
        ]
        summary = analytics_summary(lost, [], [])
        self.assertEqual(summary["lost"], 3)
        self.assertEqual(summary["resolved"], 2)
        self.assertEqual(summary["rate"], 67)

    def test_resolution_rate_is_zero_with_no_lost_reports(self):
        self.assertEqual(
            analytics_summary([], [], []),
            {"lost": 0, "resolved": 0, "rate": 0},
        )

    def test_category_and_location_normalization(self):
        self.assertEqual(canonical_category(" electronics "), "Electronics")
        self.assertEqual(canonical_category("unknown category"), "Other")
        self.assertEqual(
            canonical_location("  Central   Library, SECOND floor "),
            "central library second floor",
        )


class UITests(unittest.TestCase):
    def test_card_style_overrides_do_not_break_widget_creation(self):
        with patch("ui.components.cards.ctk.CTkFrame") as frame:
            card(object(), fg_color="#EDF3DF", border_color="#EDF3DF")

        self.assertEqual(frame.call_args.kwargs["fg_color"], "#EDF3DF")
        self.assertEqual(frame.call_args.kwargs["border_color"], "#EDF3DF")
        self.assertEqual(frame.call_args.kwargs["corner_radius"], 22)
        self.assertEqual(frame.call_args.kwargs["border_width"], 1)

    def test_open_report_details_include_owner_fields(self):
        item = {
            **report(contact="owner@example.test", image="local-image.png"),
            "id": "REPORT-1",
            "kind": "lost",
            "status": "open",
            "created_at": "2026-09-10T10:00:00+00:00",
            "updated_at": "2026-09-11T10:00:00+00:00",
        }
        with patch("ui.app.messagebox.showinfo") as showinfo:
            FindMateApp._show_report_details(object(), item, include_private=True)

        details = showinfo.call_args.args[1]
        for expected in (
            "owner@example.test", "local-image.png", "REPORT-1", item["description"],
            item["created_at"], item["updated_at"],
        ):
            self.assertIn(expected, details)


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.storage = CSVStorage(Path(self.temp.name))

    def test_missing_data_files_are_created_and_empty(self):
        self.assertEqual(self.storage.list_reports("lost"), [])
        self.assertEqual(self.storage.list_reports("found"), [])
        self.assertTrue(self.storage.match_file.exists())
        self.assertEqual(self.storage.load_settings()["threshold"], 45)

    def test_persistence_duplicates_agent_matching_and_history(self):
        agent = FindMateAgent(self.storage, threshold=45)
        lost, _ = agent.submit_report("lost", report())
        found, matches = agent.submit_report("found", report(name="Ruled notebook"))
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["id"], lost["id"])
        self.assertEqual(self.storage.list_matches()[0]["lost_id"], lost["id"])
        self.assertEqual(self.storage.list_matches()[0]["found_id"], found["id"])
        with self.assertRaises(DuplicateReportError):
            self.storage.add_report("lost", validate_report(report(name=" BLUE notebook ")))
        reopened = CSVStorage(Path(self.temp.name))
        self.assertEqual(len(reopened.list_reports("lost")), 1)
        self.assertEqual(len(reopened.list_reports("found")), 1)

    def test_corrupt_headers_are_reported_without_silent_data_loss(self):
        self.storage.lost_file.write_text("not,a,report\n1,2,3\n", encoding="utf-8")
        with self.assertRaises(StorageError):
            self.storage.list_reports("lost")
        self.assertIn("not,a,report", self.storage.lost_file.read_text(encoding="utf-8"))

    def test_incomplete_csv_rows_are_reported(self):
        self.storage.lost_file.write_text(",".join(REPORT_FIELDS) + "\nonly-id\n", encoding="utf-8")
        with self.assertRaisesRegex(StorageError, "incomplete CSV row"):
            self.storage.list_reports("lost")

    def test_resolved_match_updates_both_reports(self):
        agent = FindMateAgent(self.storage, threshold=0)
        lost, _ = agent.submit_report("lost", report())
        found, matches = agent.submit_report("found", report())
        match = self.storage.update_match(matches[0]["match_id"], "resolved")
        self.assertEqual(match["status"], "resolved")
        self.assertEqual(self.storage.get_report("lost", lost["id"])["status"], "resolved")
        self.assertEqual(self.storage.get_report("found", found["id"])["status"], "resolved")
        self.assertEqual(rank_matches(lost, self.storage.list_reports("found"), threshold=0), [])

    def test_report_edits_persist_and_deleting_a_report_removes_its_matches(self):
        agent = FindMateAgent(self.storage, threshold=0)
        lost, _ = agent.submit_report("lost", report())
        found, _ = agent.submit_report("found", report(name="Ruled notebook"))

        changed = validate_report(report(name="Updated notebook", contact="owner@example.test"))
        self.storage.update_report("lost", lost["id"], changed)
        reopened = CSVStorage(Path(self.temp.name))
        saved = reopened.get_report("lost", lost["id"])
        self.assertEqual(saved["name"], "Updated notebook")
        self.assertEqual(saved["contact"], "owner@example.test")
        self.assertEqual(saved["id"], lost["id"])
        self.assertEqual(len(reopened.list_matches()), 1)

        reopened.delete_report("found", found["id"])
        self.assertIsNone(reopened.get_report("found", found["id"]))
        self.assertEqual(reopened.list_matches(), [])

    def test_demo_seed_runs_once(self):
        self.assertTrue(self.storage.seed_demo_data())
        self.assertFalse(self.storage.seed_demo_data())
        self.assertEqual(len(self.storage.list_reports("lost")), 3)
        self.assertEqual(len(self.storage.list_reports("found")), 3)
        self.assertIsInstance(json.loads(self.storage.settings_file.read_text(encoding="utf-8")), dict)


if __name__ == "__main__":
    unittest.main()
