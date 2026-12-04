# Contractor Performance & Claims Tracker

![CI](https://github.com/Aishamdawood/contractor-claims-tracker/actions/workflows/ci.yml/badge.svg)
**[Live demo](https://aishamdawood.github.io/contractor-claims-tracker/)** · Python 3.10+ · MIT

Monthly contractor reports tell you what already went wrong. This tracker watches weekly
productivity, progress, change orders and claims as they arrive, raises **early warnings** when a
pattern turns, and prepares the **evidence** you need for a rebaselining conversation.

> **Data note:** the project data is **synthetic and illustrative**. Four contractors are scripted
> to show different patterns (one healthy control, one productivity drift, one change-order and claims
> build-up, one slipping with stuck owner-side change orders). The evidence pack supports a commercial
> discussion; it is not a legal or entitlement assessment.

## What it catches

| Alert | Rule | Why it matters |
|---|---|---|
| `PRODUCTIVITY_DRIFT` | One-sided **CUSUM** on the weekly productivity factor (earned / actual hours) against the contractor's own 8-week baseline | Catches a slow decline that no single week reveals |
| `PRODUCTIVITY_LOW` | 4-week productivity factor below 0.85 | Escalates a confirmed problem |
| `SCHEDULE_SLIP` | 4-week progress rate under 90% (warning) or 80% (critical) of plan for 3 weeks running | Separates a bad week from a trend |
| `CHANGE_ORDER_SURGE` | 6+ change orders in 4 weeks, at least 2.5x the contractor's early baseline, worth 0.6 MUSD or more | Often the first sign of a claims strategy or an unstable scope |
| `AGED_CHANGE_ORDERS` | 1.0 MUSD or more of change orders open for 8+ weeks | Unresolved orders become disputes |
| `CLAIMS_BUILDUP` | Open claims reach 2 MUSD (warning) or 5 MUSD (critical) | Sizes the dispute risk early |

**Every rule is causal:** it only uses data available up to the week it fires. A test proves that
scanning truncated data reproduces exactly the alerts a live monitor would have shown.

## Architecture

```mermaid
flowchart LR
  P[Progress and hours<br/>weekly] --> S[DuckDB store<br/>SQL aggregates]
  C[Change orders] --> S
  L[Claims] --> S
  S --> D[Detectors<br/>CUSUM, slip, surge, claims, aging]
  S --> K[Scorecard<br/>productivity, progress, commercial]
  D --> A[Alert timeline<br/>causal, replayable]
  K --> E[Scorecard and evidence pack]
  A --> O[CLI and demo page]
  E --> O
```

## Technology

| Technology | Used for |
|---|---|
| **Python 3.10+** | Typed alert records; a pure detection core with no I/O |
| **DuckDB** | In-process SQL for aggregations: commercial exposure as of any week, change orders by category |
| **pandas + NumPy** | Time-series handling, rolling windows, and the CUSUM statistic |
| **CUSUM (statistical process control)** | Transparent drift detection with a stated slack and threshold, instead of an opaque model |
| **argparse** | Dependency-free CLI: `generate`, `replay`, `scorecard`, `evidence` |
| **pytest + ruff** | 17 tests: CUSUM behaviour, scripted patterns found, no alerts for the healthy control, causality, SQL versus pandas cross-check, CLI |
| **GitHub Actions** | Lint and tests on Python 3.10 to 3.12 for every push |
| **Vanilla JS + SVG** | A replay page (`docs/index.html`) that scrubs the project week by week |

I chose process-control statistics over a machine-learning model on purpose: project controls teams
need to explain *why* an alert fired, and CUSUM does that with two parameters.

## Quickstart

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

ctrack generate --out data          # regenerate the synthetic project
ctrack replay                       # alerts as they would have fired
ctrack replay --week 20             # what a live monitor would have shown in week 20
ctrack scorecard                    # contractor scorecard
ctrack evidence --contractor "Contractor C"
```

### Alert replay

```text
Week 16  [WARNING ] Contractor C  CHANGE_ORDER_SURGE: 7 change orders worth 1.51 MUSD raised in the last 4 weeks (baseline about 2.0 per 4 weeks).
Week 18  [WARNING ] Contractor B  PRODUCTIVITY_DRIFT: Productivity has drifted below its baseline (PF 0.93 over the last 4 weeks vs 0.99).
Week 20  [WARNING ] Contractor D  SCHEDULE_SLIP: 4-week progress rate has been below 90% of plan for 3 weeks (SPI 0.87).
Week 22  [WARNING ] Contractor C  CLAIMS_BUILDUP: Open claims total 2.17 MUSD (threshold 2.0).
Week 23  [WARNING ] Contractor D  AGED_CHANGE_ORDERS: 3 change orders open 8+ weeks, worth 1.50 MUSD.
Week 24  [CRITICAL] Contractor B  PRODUCTIVITY_LOW: 4-week productivity factor is 0.83, below 0.85.
Week 24  [WARNING ] Contractor B  SCHEDULE_SLIP: 4-week progress rate has been below 90% of plan for 3 weeks (SPI 0.88).
Week 27  [CRITICAL] Contractor C  CLAIMS_BUILDUP: Open claims total 5.64 MUSD (threshold 5.0).
Week 30  [CRITICAL] Contractor D  SCHEDULE_SLIP: 4-week progress rate has been below 80% of plan for 3 weeks (SPI 0.76).
```

### Scorecard (week 30)

```text
Contractor scorecard, week 30
============================
Contractor     Overall    RAG  PF(4w)  SPI(4w)  Exposure  Alerts
Contractor A        98  GREEN    1.00     1.01     0.29M       0
Contractor B        43    RED    0.77     0.84     2.58M       3
Contractor C        59    RED    1.00     0.99     8.51M       3
Contractor D        66  AMBER    1.03     0.76     2.14M       3
```

The overall score weights productivity 35%, progress 25%, and commercial exposure 40%
(pending change orders plus open claims, scaled so 6 MUSD scores zero). Green is 80 or more, amber 60
or more. All constants are in `src/ctracker/scorecard.py`.

## Data format

Three CSV files in `data/`:

| File | Columns |
|---|---|
| `progress.csv` | `contractor, week, planned_pct, actual_pct, earned_hours, actual_hours` |
| `change_orders.csv` | `co_id, contractor, week_raised, value_musd, category, days_impact, final_status, week_closed` |
| `claims.csv` | `claim_id, contractor, week_raised, value_musd, basis, week_closed` |

Leave `week_closed` empty while an item is still open. Change-order categories are
`owner_scope_change`, `design_change`, `site_condition`, `owner_delay` (owner side) and
`contractor_initiated`.

## Project layout

```text
src/ctracker/  generate.py, store.py (DuckDB), detect.py, scorecard.py, report.py, cli.py
tests/         generator, detectors, store and scorecard, CLI
data/          synthetic project CSVs
docs/          index.html (front page + replay demo), architecture.md
```

## Live demo (GitHub Pages)

In the repository settings choose **Pages**, then **Deploy from a branch**, branch `main`, folder
`/docs`. The page appears at `https://aishamdawood.github.io/contractor-claims-tracker/`.

## Limitations and roadmap

- Thresholds and the scorecard weights are illustrative, not calibrated on real project data.
- Productivity is measured as earned over actual hours; real measurement needs agreed rules of credit.
- Detectors run per contractor; they do not yet look across contractors or work packages.
- Planned: per-work-package tracking, a live ingest endpoint, and feeding alerts to the
  multi-agent project control tower in this portfolio.

## License

MIT
