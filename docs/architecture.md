# Architecture and method

```mermaid
flowchart LR
  P[Progress] --> S[DuckDB store]
  C[Change orders] --> S
  L[Claims] --> S
  S --> D[Detectors]
  S --> K[Scorecard]
  D --> A[Alert timeline]
  K --> E[Evidence pack]
```

## Method

1. **Store** (`store.py`): the three tables are registered in DuckDB. SQL computes commercial
   exposure as of any week and change orders by category. Open items are those raised on or before
   the week and not yet closed by it.
2. **Productivity drift** (`detect.py`): per contractor, the first 8 weeks set a baseline mean and
   standard deviation. A one-sided lower CUSUM, `S = max(0, S + (mu0 - x)/sigma - k)`, alerts when it
   exceeds `h` (k = 0.5, h = 4, the textbook defaults for catching a one-sigma shift).
3. **Schedule slip**: the rolling 4-week progress rate against plan must stay under a threshold for
   three consecutive weeks, so a single bad week does not alert.
4. **Change-order surge**: 4-week count and value against the contractor's own early baseline, with
   absolute floors so a quiet contractor does not trigger on one order.
5. **Claims and aging**: open claim value thresholds; pending change-order value older than 8 weeks.
6. **Scorecard**: productivity and progress scaled 0 to 100 between 0.7 and 1.0; commercial score
   falls linearly with exposure; weighted into an overall score and a RAG status.
7. **Evidence pack**: scorecard, owner-side versus contractor-initiated change-order days, claims
   raised, and alerts to date, as Markdown.

## Design decisions

- **Causal by construction.** Rules use only past data, so a replay equals live monitoring. A test
  enforces this.
- **Explainable thresholds.** Each rule has a named constant, so users can tune sensitivity and
  explain every alert.
- **SQL where it fits, pandas where it fits.** Set-based aggregation runs in DuckDB; ordered,
  windowed logic runs in pandas.

## Known limitations

See the README. The main gap is calibration against real project data.
