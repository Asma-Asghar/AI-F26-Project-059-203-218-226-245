# FindMate project guide

## Overview

FindMate is a desktop campus lost-and-found helper. Its purpose is to make it easier for a student or staff member to report a missing item, capture a discovered item, and inspect explainable ranked candidate matches. It stores data locally and leaves final match decisions to people.

## Installation and execution

```powershell
python -m pip install -r requirements.txt
python main.py
```

Terminal alternative:

```powershell
python cli.py
```

Run all tests:

```powershell
python -m unittest discover -v
```

## Application features

- **Welcome and dashboard:** entry screen, live report counts, resolution progress, weekly activity, recent candidates, agent state, and shortcuts.
- **Lost/found reports:** validated multi-section forms, optional photo upload and local image preview, reset action, unique IDs, duplicate prevention, and automatic comparison after submission.
- **Explore items:** live text search, category and location filters, date/name sorting, image/category cards, and private-by-default contact information.
- **Matching center:** compatible report selection, a visible scan state, ranked candidates, side-by-side details, a circular score display, weighted factor contribution bars, strength labels, and confirm/reject actions.
- **My reports:** filter by report kind and status; edit, resolve, or delete an entry with confirmation.
- **Match history:** suggested, confirmed, rejected, and resolved candidate records with dates and factor data; CSV export.
- **Analytics:** actual local report counts, categories, weekly dates, normalized locations, and resolution statistics.
- **Settings and About:** persisted light/dark theme, configurable threshold, report export, confirmed demo reset, proposal-based team information, algorithm explanation, and technologies.
- **CLI:** interactive report submission, browsing, match-history viewing, and CSV export.

## Agent architecture

1. **Perception:** accept a lost or found report from a GUI form or terminal prompt.
2. **Processing:** normalize spacing and case for comparisons, validate required fields and ISO dates, detect duplicates, and save the accepted report.
3. **Decision making:** compare only compatible categories across lost/found kinds. Resolved reports are excluded. A weighted set of transparent similarity factors produces a bounded score from 0 to 100.
4. **Action:** save ranked candidate details to local CSV history. If no candidate meets the configured threshold, the report remains saved and can be compared when another report arrives.
5. **Human review:** the user confirms or rejects candidates. A resolved case updates both reports and the match record.

```mermaid
flowchart TD
    A[Lost or found report] --> B[Validate required fields and date]
    B -->|Invalid| C[Show validation feedback]
    B -->|Valid| D[Normalize and check duplicates]
    D -->|Duplicate| E[Ask user to review existing report]
    D -->|New| F[Persist report and optional local image]
    F --> G[Find compatible opposite-kind open reports]
    G --> H[Calculate six weighted similarity factors]
    H --> I[Apply configured score threshold]
    I -->|Candidates| J[Rank and explain suggestions]
    I -->|No candidates| K[Keep report for future matching]
    J --> L{Human review}
    L -->|Confirm| M[Record confirmed candidate]
    L -->|Reject| N[Record rejected candidate]
    M --> O{Item returned?}
    O -->|Yes| P[Mark match and reports resolved]
```

## Similarity formula and interpretation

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

Text factors tokenize normalized words and compute Jaccard overlap; a character sequence comparison supplements short or partially similar phrases. Category is an exact normalized match. Date proximity decreases linearly over 30 days, and becomes zero outside that period. Factor values are in `[0, 1]`; the weighted score is bounded to `[0, 100]`. The default threshold of 45 is user-configurable. The score is a heuristic, not a probability.

| Score | Label |
|---:|---|
| 85–100 | Strong Match |
| 70–84.99 | Potential Match |
| 0–69.99 | Weak Match |

## Local data

| File | Contents |
|---|---|
| `data/lost_reports.csv` | Lost item descriptions and report status |
| `data/found_reports.csv` | Found item descriptions and report status |
| `data/match_history.csv` | Pair IDs, score, serialized factor values, and review status |
| `data/settings.json` | Theme, score threshold, and first-run demo state |
| `data/images/` | Locally copied photos with unique file names |

If a data file is absent, storage initialization creates it with its expected header. Incorrect headers and malformed rows raise explicit storage errors; the file is retained for recovery. Runtime records are excluded from Git. Back up `data/` manually when needed.

## Analytics and match history

The Dashboard and Analytics page share the following definition:

```text
resolution rate = unique resolved lost reports / total lost reports × 100
```

If there are no lost reports, the rate is `0%`. Resolved counts are unique lost-report IDs so that multiple match rows cannot inflate the value.

The weekly reporting trend uses report dates for today and the previous six calendar days. Missing and invalid dates contribute zero; chart labels remain integer report counts. Category values are matched to configured labels, with unknown values grouped as `Other`. Location values are normalized for counting and displayed as the grouped location.

Match History renders only readable lost/found pairs and warns when stale rows reference deleted reports. Factor JSON and malformed scores are handled safely, and an export is still available for valid CSV history. Page rebuilds reread CSV data so report, resolution, deletion, and match changes appear when the page is reopened.

## Folder map

```text
config.py                  Shared configuration
validators.py              Report validation and normalization
storage.py                 CSV and local file persistence
matcher.py                 Similarity features, score, and rank functions
agent.py                   Matching pipeline orchestration
cli.py                     Terminal interface
main.py                    Desktop application launcher
ui/
  app.py                   Welcome, dashboard, and application pages
  pages/__init__.py        Navigation metadata
  components/cards.py      Shared card, section, and pill components
assets/
  icons/                   Reserved for additional local icon assets
  images/                  Reserved for optional local illustrations
data/                      Runtime data; ignored by Git
tests/test_findmate.py     Validation, matching, and storage checks
docs/PROJECT_GUIDE.md      This guide
```

## Sample demonstration

The first GUI launch seeds a small set of fictional notebook, earbuds, ID-card, and water-bottle reports, then calculates actual candidates with the same matcher used for user submissions. In the demo:

1. Open **Matching Center** and select the blue notebook or earbuds report.
2. Inspect the found item, score, strength label, and six factor contributions.
3. Confirm or reject the candidate and inspect the new status under **Match History**.
4. Open **Analytics** to see counts generated from the local CSV records.
5. Submit another lost or found report to see an immediate comparison.

Use **Settings → Restore demo data** to restore the fictional starting dataset. This action explicitly replaces reports and match history on the current device.

## Five-minute presentation guide

1. **0:00–0:35 — Problem:** explain the friction of campus notice boards and messages.
2. **0:35–1:15 — Proposal and scope:** explain local CSV storage and why the agent is rule-based, not machine learning.
3. **1:15–2:00 — Report:** create a lost item and point out validation, unique report ID, and private contact data.
4. **2:00–3:20 — Agent:** compare the report with a found report; explain categories, weights, Jaccard overlap, date proximity, ranked score, and human confirmation.
5. **3:20–4:00 — Data and analytics:** show the resulting CSV-backed history and actual-data charts.
6. **4:00–4:35 — Reliability:** mention duplicate checks, missing-file creation, tests, and local image handling.
7. **4:35–5:00 — Limitations and close:** acknowledge heuristic scoring and lack of cross-device synchronization; restate the project's value.

## Suggested viva questions and answers

1. **What makes this an intelligent agent?** It perceives item reports, normalizes and compares them, applies explicit rules to rank candidates, and takes the action of presenting suggestions or retaining unmatched reports.
2. **Is this machine learning?** No. It is an explainable deterministic rule-based system; no model is trained.
3. **How is the score calculated?** Six normalized factor values are multiplied by their stated weights and summed, then multiplied by 100.
4. **Why use Jaccard similarity?** It compares overlap in the words present in two reports without requiring the same word order.
5. **Why is category a hard compatibility requirement?** A category mismatch is unlikely to identify the same object; comparing same-category reports also makes the ranking more meaningful.
6. **What happens when no match is found?** The report stays in CSV and can be compared with future reports.
7. **How are duplicates prevented?** A normalized signature of name, category, location, and date is checked before insert.
8. **How is persistence implemented?** Python's CSV and JSON libraries store reports, matching history, and preferences locally.
9. **Why can the score not be called a probability?** The factors and weights are heuristic and have not been calibrated against a representative labeled dataset.
10. **How could the agent improve?** Evaluate candidate rankings with consented labeled examples, tune weights, handle campus-specific synonyms, and compare outcomes before considering supervised learning.
11. **How are dates used?** A linear proximity factor starts at 1 for the same date and decreases to 0 at 30 days.
12. **What data is private?** Contact information is collected optionally but is not shown in public item cards or details.
13. **What happens to resolved reports?** They remain in history but are excluded from active matching.
14. **Why keep a CLI?** It provides a lightweight terminal path to submit and inspect data without relying on the desktop UI.
15. **What are key limitations?** Matching is heuristic, categories must match exactly, data is local to one computer, and image uploads are not automatically resized.

## Suggested division among five members

| Member (proposal roll number) | Suggested ownership |
|---|---|
| Abdullah Subhani (24014119-059) | Report forms, validation, and local report storage |
| Abdul Rehman (24014119-203) | CLI and persistence testing / backup workflow |
| Umair Bajwa (24014119-218) | Similarity factors, weighted matcher, and score tests |
| Sufyan Ashraf (24014119-226) | Explore, matching center, and match history |
| Asma Asghar (24014119-245) | Bento dashboard, analytics, settings, and integration |

The final integration, review, documentation, and presentation should be shared by all members, consistent with the approved proposal.

## Limitations

- Rule-based heuristic scores are not probabilities and have not been calibrated against labeled campus outcomes.
- Categories require an exact normalized match; aliases such as “ID” and “ID & Cards” are not merged.
- Data and photos remain on one computer. There is no account system or multi-user synchronization.
- The app does not expose contact information by default, but people with access to local CSV files can inspect it.
- The application requires its declared Python packages and a graphical display for the desktop experience.
- The initial demo records are fictional and are clearly separate from user-submitted records only by their published documentation; resetting demo replaces current records.
