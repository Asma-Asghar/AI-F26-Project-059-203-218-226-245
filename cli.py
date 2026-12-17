"""Interactive terminal interface for FindMate."""

import argparse
import csv
from pathlib import Path

from agent import FindMateAgent
from storage import CSVStorage
from validators import ValidationError


def _show_reports(storage: CSVStorage, kind: str) -> None:
    rows = storage.list_reports(kind)
    print(f"\n{kind.title()} reports ({len(rows)})")
    for row in rows:
        print(f"  {row['id']}  {row['name']} · {row['category']} · {row['location']} · {row['status']}")
    if not rows:
        print("  No reports yet.")


def _prompt_report(kind: str) -> dict[str, str]:
    title = "Lost" if kind == "lost" else "Found"
    print(f"\n{title} item report")
    return {
        "name": input("Item name: ").strip(),
        "category": input("Category (e.g. Electronics): ").strip(),
        "description": input("Description: ").strip(),
        "color": input("Color: ").strip(),
        "location": input("Location: ").strip(),
        "date": input("Date (YYYY-MM-DD): ").strip(),
        "contact": input("Contact (optional): ").strip(),
    }


def run_cli(storage: CSVStorage | None = None) -> None:
    storage = storage or CSVStorage()
    settings = storage.load_settings()
    agent = FindMateAgent(storage, float(settings.get("threshold", 45)))
    menu = "\nFindMate CLI — 1 Lost · 2 Found · 3 Browse · 4 Matches · 5 Export history · 0 Exit"
    while True:
        print(menu)
        choice = input("> ").strip()
        if choice == "0":
            return
        if choice in {"1", "2"}:
            kind = "lost" if choice == "1" else "found"
            try:
                report, matches = agent.submit_report(kind, _prompt_report(kind))
                print(f"Saved report {report['id']}.")
                if matches:
                    print("Ranked candidates:")
                    for match in matches:
                        print(f"  {match['score']:.1f}% · {match['strength']} · {match['name']} at {match['location']}")
                else:
                    print("No candidate currently meets the threshold. This report is saved for future matching.")
            except (ValidationError, ValueError) as exc:
                print(f"Could not save report: {exc}")
        elif choice == "3":
            _show_reports(storage, "lost")
            _show_reports(storage, "found")
        elif choice == "4":
            matches = storage.list_matches()
            print(f"\nMatch history ({len(matches)})")
            for match in matches:
                print(f"  {match['score']}% · {match['status']} · lost {match['lost_id']} ↔ found {match['found_id']}")
            if not matches:
                print("  No match candidates yet.")
        elif choice == "5":
            target = Path(input("Export path [match_history_export.csv]: ").strip() or "match_history_export.csv")
            storage.export_matches(target)
            print(f"Exported {len(storage.list_matches())} records to {target}.")
        else:
            print("Choose one of the listed options.")


def main() -> None:
    parser = argparse.ArgumentParser(description="FindMate terminal interface")
    parser.add_argument("--seed-demo", action="store_true", help="add fictional demo reports if not seeded")
    args = parser.parse_args()
    try:
        storage = CSVStorage()
        if args.seed_demo:
            print("Demo data added." if storage.seed_demo_data() else "Demo data already initialized.")
        run_cli(storage)
    except StorageError as exc:
        print(f"FindMate data error: {exc}")
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
