"""Perception, matching, decision, and action orchestration."""

from typing import Any

from matcher import rank_matches
from storage import CSVStorage
from validators import validate_report


class FindMateAgent:
    """Run the explainable local rule-based matching pipeline."""

    def __init__(self, storage: CSVStorage, threshold: float = 45):
        if not 0 <= threshold <= 100:
            raise ValueError("Matching threshold must be between 0 and 100.")
        self.storage = storage
        self.threshold = threshold

    def submit_report(self, kind: str, raw_data: dict[str, Any]) -> tuple[dict[str, str], list[dict[str, Any]]]:
        """Validate and persist a report, then find ranked candidates."""
        if kind not in {"lost", "found"}:
            raise ValueError("Report kind must be 'lost' or 'found'.")
        report = self.storage.add_report(kind, validate_report(raw_data))
        matches = self.find_matches(report, kind)
        return report, matches

    def find_matches(self, report: dict[str, Any], kind: str) -> list[dict[str, Any]]:
        if kind == "lost":
            candidates = self.storage.list_reports("found")
            ranked = rank_matches(report, candidates, self.threshold)
            lost_id = report["id"]
        elif kind == "found":
            candidates = [row for row in self.storage.list_reports("lost") if row["status"] != "resolved"]
            ranked = rank_matches(report, candidates, self.threshold)
            lost_id = ""
        else:
            raise ValueError("Report kind must be 'lost' or 'found'.")

        for candidate in ranked:
            if kind == "lost":
                match_lost_id, match_found_id = lost_id, candidate["id"]
            else:
                match_lost_id, match_found_id = candidate["id"], report["id"]
            saved = self.storage.save_match(
                match_lost_id, match_found_id, candidate["score"], candidate["factors"]
            )
            candidate["match_id"] = saved["id"]
            candidate["match_status"] = saved["status"]
        return ranked

    def refresh_matches(self) -> list[dict[str, Any]]:
        matches: list[dict[str, Any]] = []
        found = [row for row in self.storage.list_reports("found") if row["status"] != "resolved"]
        for lost in self.storage.list_reports("lost"):
            if lost["status"] == "resolved":
                continue
            matches.extend({**candidate, "lost_item": lost} for candidate in rank_matches(lost, found, self.threshold))
        matches.sort(key=lambda item: item["score"], reverse=True)
        return matches
