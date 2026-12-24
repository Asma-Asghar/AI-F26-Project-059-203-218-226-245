# FindMate — Find What Matters

FindMate is a local-first campus lost-and-found application. Students and staff can report belongings, browse open reports, and review ranked lost/found candidates produced by an explainable rule-based agent. Reports, images, settings, and match history are stored on the current computer.

> **AI scope:** FindMate uses deterministic text and rule-based similarity. It does not implement machine learning or deep learning. Its scores are heuristic rankings, not statistically calibrated probabilities.

## Features

- Bento-style CustomTkinter desktop experience, with light and dark themes.
- Lost/found reporting, date and field validation, duplicate prevention, optional local photo storage.
- Weighted matching with factor-level explanations and a configurable threshold.
- Item search, category/location filtering, report editing/deletion/resolution, match decisions, CSV export.
- Data-driven dashboard and Matplotlib analytics.
- Interactive terminal interface (`python cli.py`) and automated tests.
- Fictional campus demo records are seeded on the first desktop launch.

## Requirements and installation

Python 3.10 or later is recommended. On Windows, install and launch from the repository root:

```powershell
python -m pip install -r requirements.txt
python main.py
```

The terminal interface is available without starting the GUI:

```powershell
python cli.py
```

Run the automated test suite:

```powershell
python -m unittest discover -v
```

The project is designed for local execution. It does not need paid APIs, cloud hosting, or external automation services. A working desktop display is required for the graphical interface.

## First use

The first desktop launch creates `data/` CSV files and adds fictional demo reports. Try **Matching Center** to inspect candidate rankings and factor contributions. Submit a found report to run the agent immediately, or submit a lost report and return to it later. Candidate matches are suggestions and need a person to confirm them.

To restore the demonstration dataset, open **Settings → Restore demo data**. This confirmation replaces existing local reports and match history.

## Matching model

Reports are normalized and compared only across lost/found types with the same category. Resolved reports are excluded. Keyword Jaccard overlap and character-level similarity compare text fields. Date proximity decays linearly to zero at 30 days.

```text
score = 100 × (
    0.25 × name similarity
  + 0.25 × description similarity
  + 0.20 × category match
  + 0.15 × location similarity
  + 0.10 × color similarity
  + 0.05 × date proximity
)
```

Initial labels are **Strong Match** (85–100), **Potential Match** (70–84), and **Weak Match** (below 70). The default display threshold is 45 and can be changed in Settings. Each factor is shown in the matching center so students can explain the agent's decision.

## Data and privacy

The app stores records in `data/lost_reports.csv`, `data/found_reports.csv`, and `data/match_history.csv`; settings are local JSON and optional uploaded photos are copied to `data/images/` under unique names. These runtime data files are git-ignored. Contact details are not displayed in public item cards or details. Keep local backups if the records matter; this app does not synchronize between computers.

Missing CSV files are created automatically. Invalid CSV headers or malformed content raise a visible storage error instead of silently overwriting the user's file.

## Analytics and match history

- Resolution rate is `unique lost reports with resolved status / total lost reports × 100`.
- A zero lost-report count produces a resolution rate of `0%`.
- The Dashboard and Analytics page use the same lost-report summary.
- The weekly chart covers the most recent seven calendar days and counts reports by their report date.
- Daily, category, and lost-versus-found values are integer report counts. Categories and locations are normalized for chart grouping.
- Match History rereads the CSV-backed pairs and clearly identifies stale records that reference deleted reports.

## Project structure

```text
main.py                 Desktop application entry point
cli.py                  Interactive terminal interface
agent.py                Report processing and matching orchestration
matcher.py              Explainable similarity functions and ranking
storage.py              CSV/JSON/image persistence
validators.py           Input validation and text normalization
config.py               Paths, categories, defaults, and score weights
ui/app.py               FindMate desktop pages and interactions
ui/pages/               Navigation metadata for the app pages
ui/components/          Reusable cards and typography helpers
assets/icons/           Optional local icons
assets/images/          Optional local illustrations
data/                   Local runtime CSV files and images (git-ignored)
tests/                  Focused standard-library test suite
docs/                   Demo, architecture, and presentation guide
assets/                 Optional local visual assets
```

## Documentation

See [docs/PROJECT_GUIDE.md](docs/PROJECT_GUIDE.md) for the architecture diagram, detailed workflow, folder map, demo script, limitations, five-minute presentation plan, viva questions, and suggested five-member task division.

## Proposal and team

The approved [PROPOSAL.md](PROPOSAL.md) is preserved. Its team names and roll numbers are also displayed in the About page. This project remains on the original team repository and branch.
