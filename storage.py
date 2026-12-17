"""CSV persistence for FindMate reports, matches, settings, and images."""

import csv
from datetime import datetime
import json
from pathlib import Path
import shutil
from typing import Any
from uuid import uuid4

from config import (
    DATA_DIR,
    DEFAULT_SETTINGS,
    FOUND_FILE,
    IMAGE_DIR,
    LOST_FILE,
    MATCH_FIELDS,
    MATCH_FILE,
    REPORT_FIELDS,
    SETTINGS_FILE,
)
from validators import normalize_text


class StorageError(RuntimeError):
    """Raised when persistent data cannot be read or written safely."""


class DuplicateReportError(ValueError):
    """Raised when a near-identical report already exists."""


def timestamp() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class CSVStorage:
    """Small CSV repository that creates missing files and preserves bad data."""

    def __init__(self, data_dir: Path | str = DATA_DIR):
        self.data_dir = Path(data_dir)
        self.image_dir = self.data_dir / "images"
        self.lost_file = self.data_dir / LOST_FILE.name
        self.found_file = self.data_dir / FOUND_FILE.name
        self.match_file = self.data_dir / MATCH_FILE.name
        self.settings_file = self.data_dir / SETTINGS_FILE.name
        self.initialize()

    def initialize(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.image_dir.mkdir(parents=True, exist_ok=True)
        for path, fields in (
            (self.lost_file, REPORT_FIELDS),
            (self.found_file, REPORT_FIELDS),
            (self.match_file, MATCH_FIELDS),
        ):
            if not path.exists():
                self._write_rows(path, fields, [])
        if not self.settings_file.exists():
            self.save_settings(DEFAULT_SETTINGS)

    @staticmethod
    def _write_rows(path: Path, fields: tuple[str, ...], rows: list[dict[str, Any]]) -> None:
        try:
            with path.open("w", newline="", encoding="utf-8-sig") as file:
                writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
                writer.writeheader()
                writer.writerows(rows)
        except OSError as exc:
            raise StorageError(f"Could not write {path.name}: {exc}") from exc

    @staticmethod
    def _read_rows(path: Path, fields: tuple[str, ...]) -> list[dict[str, str]]:
        try:
            with path.open("r", newline="", encoding="utf-8-sig") as file:
                reader = csv.DictReader(file)
                if reader.fieldnames is None or not set(fields).issubset(reader.fieldnames):
                    raise StorageError(f"{path.name} has an invalid or incomplete CSV header.")
                rows = []
                for row in reader:
                    if None in row:
                        raise StorageError(f"{path.name} contains a malformed CSV row.")
                    if any(row.get(field) is None for field in fields):
                        raise StorageError(f"{path.name} contains an incomplete CSV row.")
                    rows.append({field: (row.get(field) or "").strip() for field in fields})
                return rows
        except OSError as exc:
            raise StorageError(f"Could not read {path.name}: {exc}") from exc
        except csv.Error as exc:
            raise StorageError(f"{path.name} is not valid CSV: {exc}") from exc
        except UnicodeError as exc:
            raise StorageError(f"{path.name} is not valid UTF-8 CSV: {exc}") from exc

    def list_reports(self, kind: str) -> list[dict[str, str]]:
        return self._read_rows(self._report_path(kind), REPORT_FIELDS)

    def get_report(self, kind: str, report_id: str) -> dict[str, str] | None:
        return next((row for row in self.list_reports(kind) if row["id"] == report_id), None)

    def _report_path(self, kind: str) -> Path:
        if kind == "lost":
            return self.lost_file
        if kind == "found":
            return self.found_file
        raise ValueError("Report kind must be 'lost' or 'found'.")

    def add_report(self, kind: str, data: dict[str, Any]) -> dict[str, str]:
        path = self._report_path(kind)
        rows = self._read_rows(path, REPORT_FIELDS)
        if self.is_duplicate(data, rows):
            raise DuplicateReportError("A similar report already exists. Review My Reports before submitting again.")
        now = timestamp()
        report = {field: str(data.get(field, "") or "").strip() for field in REPORT_FIELDS}
        report.update({"id": uuid4().hex[:10].upper(), "status": "open", "created_at": now, "updated_at": now})
        rows.append(report)
        self._write_rows(path, REPORT_FIELDS, rows)
        return report

    @staticmethod
    def is_duplicate(data: dict[str, Any], rows: list[dict[str, Any]]) -> bool:
        signature = tuple(normalize_text(data.get(key, "")) for key in ("name", "category", "location", "date"))
        return any(
            signature == tuple(normalize_text(row.get(key, "")) for key in ("name", "category", "location", "date"))
            and row.get("status", "open") != "resolved"
            for row in rows
        )

    def update_report(self, kind: str, report_id: str, updates: dict[str, Any]) -> dict[str, str]:
        path = self._report_path(kind)
        rows = self._read_rows(path, REPORT_FIELDS)
        current = next((row for row in rows if row["id"] == report_id), None)
        if current is None:
            raise StorageError(f"Report {report_id} was not found.")
        for key in REPORT_FIELDS:
            if key in updates and key not in {"id", "created_at"}:
                current[key] = str(updates[key] or "").strip()
        current["updated_at"] = timestamp()
        self._write_rows(path, REPORT_FIELDS, rows)
        return current

    def delete_report(self, kind: str, report_id: str) -> None:
        path = self._report_path(kind)
        rows = self._read_rows(path, REPORT_FIELDS)
        kept = [row for row in rows if row["id"] != report_id]
        if len(kept) == len(rows):
            raise StorageError(f"Report {report_id} was not found.")
        self._write_rows(path, REPORT_FIELDS, kept)
        if kind == "lost":
            matches = [row for row in self.list_matches() if row["lost_id"] != report_id]
        else:
            matches = [row for row in self.list_matches() if row["found_id"] != report_id]
        self._write_rows(self.match_file, MATCH_FIELDS, matches)

    def list_matches(self) -> list[dict[str, str]]:
        return self._read_rows(self.match_file, MATCH_FIELDS)

    def save_match(self, lost_id: str, found_id: str, score: float, factors: dict[str, float]) -> dict[str, str]:
        rows = self.list_matches()
        existing = next((row for row in rows if row["lost_id"] == lost_id and row["found_id"] == found_id), None)
        if existing:
            existing["score"] = f"{score:.2f}"
            existing["factors"] = json.dumps(factors, sort_keys=True)
            existing["updated_at"] = timestamp()
            match = existing
        else:
            match = {
                "id": uuid4().hex[:10].upper(),
                "lost_id": lost_id,
                "found_id": found_id,
                "score": f"{score:.2f}",
                "factors": json.dumps(factors, sort_keys=True),
                "status": "suggested",
                "created_at": timestamp(),
                "updated_at": timestamp(),
            }
            rows.append(match)
        self._write_rows(self.match_file, MATCH_FIELDS, rows)
        return match

    def update_match(self, match_id: str, status: str) -> dict[str, str]:
        allowed = {"suggested", "confirmed", "rejected", "resolved"}
        if status not in allowed:
            raise ValueError(f"Match status must be one of {sorted(allowed)}.")
        rows = self.list_matches()
        match = next((row for row in rows if row["id"] == match_id), None)
        if match is None:
            raise StorageError(f"Match {match_id} was not found.")
        match.update(status=status, updated_at=timestamp())
        self._write_rows(self.match_file, MATCH_FIELDS, rows)
        if status == "resolved":
            self._set_report_status(match["lost_id"], "resolved")
            self._set_report_status(match["found_id"], "resolved")
        elif status == "confirmed":
            self._set_report_status(match["lost_id"], "matched")
            self._set_report_status(match["found_id"], "matched")
        elif status == "rejected":
            for report_id, kind in ((match["lost_id"], "lost"), (match["found_id"], "found")):
                report = self.get_report(kind, report_id)
                if report and report["status"] == "matched":
                    self._set_report_status(report_id, "open", kind)
        return match

    def _set_report_status(self, report_id: str, status: str, kind: str | None = None) -> None:
        for report_kind in ([kind] if kind else ["lost", "found"]):
            report = self.get_report(report_kind, report_id)
            if report:
                self.update_report(report_kind, report_id, {"status": status})
                return

    def save_image(self, source: Path | str) -> str:
        source_path = Path(source)
        if not source_path.is_file():
            raise StorageError("Selected image could not be found.")
        suffix = source_path.suffix.lower()
        if suffix not in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}:
            raise StorageError("Choose a PNG, JPEG, GIF, WEBP, or BMP image.")
        destination = self.image_dir / f"{uuid4().hex}{suffix}"
        try:
            shutil.copy2(source_path, destination)
        except OSError as exc:
            raise StorageError(f"Could not save the selected image: {exc}") from exc
        return str(destination)

    def load_settings(self) -> dict[str, Any]:
        try:
            settings = json.loads(self.settings_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise StorageError(f"Could not read settings: {exc}") from exc
        return {**DEFAULT_SETTINGS, **settings}

    def save_settings(self, settings: dict[str, Any]) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        try:
            self.settings_file.write_text(
                json.dumps({**DEFAULT_SETTINGS, **settings}, indent=2),
                encoding="utf-8",
            )
        except OSError as exc:
            raise StorageError(f"Could not save settings: {exc}") from exc

    def export_matches(self, destination: Path | str) -> Path:
        target = Path(destination)
        self._write_rows(target, MATCH_FIELDS, self.list_matches())
        return target

    def seed_demo_data(self) -> bool:
        settings = self.load_settings()
        if settings.get("sample_data_seeded"):
            return False
        samples = {
            "lost": [
                ("Blue notebook", "Books & Stationery", "A5 ruled notebook with a small astronomy sticker.", "Blue", "Library, second floor", "2026-09-10"),
                ("Wireless earbuds", "Electronics", "White earbuds in a compact charging case.", "White", "Engineering Block, Lab 3", "2026-09-13"),
                ("Student ID card", "ID & Cards", "Student card in a clear sleeve.", "Clear", "Main cafeteria", "2026-09-15"),
            ],
            "found": [
                ("Ruled notebook", "Books & Stationery", "Blue A5 notebook with astronomy sticker on the cover.", "Blue", "Central Library, floor 2", "2026-09-11"),
                ("Earbud case", "Electronics", "White wireless earbuds and charging case.", "White", "Engineering Block lab 3", "2026-09-13"),
                ("Water bottle", "Water Bottles", "Green steel bottle left near the gym.", "Green", "Sports Center", "2026-09-14"),
            ],
        }
        for kind, records in samples.items():
            if not self.list_reports(kind):
                for name, category, description, color, location, day in records:
                    self.add_report(
                        kind,
                        {"name": name, "category": category, "description": description, "color": color,
                         "location": location, "date": day, "contact": "", "image": ""},
                    )
        settings["sample_data_seeded"] = True
        self.save_settings(settings)
        return True
