# Data contracts / safe normalization

## Source and grain
- `datasets_manifest.csv` — unique dataset ID; market, original currency, flight dates, frozen as-of.
- Workbook 00 — signed campaign budget, IO/line budgets, primary KPI, amount basis, service quality guardrails; actual contract terms override heuristics.
- SDF-style 00 files — as-of setting snapshots, not original signed budgets.
- Standard 01 — `(dataset_id, date, line_item_id)` unique. Source of advertiser-billed spend, impressions, clicks, conversions and relevant KPI numerators/denominators.
- Breakdowns 02–06 — slice independently by creative, inventory, device, geography and demographic; do **not** union across slices to calculate the Standard total. Some secondary detail reconciliation warnings remain.
- 07 — insertion-order × hour, not line-level; 08 optional; 09 cumulative reach (non-additive across dates or lines); 10 main and secondary Floodlight; 11 independent monitored-impressions population; 12 UTC change history.

## Rules
- **Use `Revenue (Adv Currency)` for advertiser cost.** Fees/markup already included; never double-add.
- Strictly scope all IDs to dataset/workspace. Preserve numeric-looking IDs as strings. Require matching campaign currency; no implicit FX; JPY has zero minor decimals.
- Convert percent text once: `0.11%` → `0.0011`. Workbook decimal proportions remain decimal fractions.
- Pacing = observed advertiser spend / expected spend through as-of. Even pacing from contracted flight unless an approved flighting schedule exists. UNDER <0.90, ON_TRACK 0.90–1.10, OVER >1.10 (or early exhausted budget).
- KPI index = target/actual for lower-is-better KPIs, actual/target for higher-is-better KPIs; GOOD ≥0.95, else LOW, if valid. Three-day trailing ratio-of-sums, not mean of daily rates.
- Quadrants Q1 good pace / good KPI, Q2 good pace / low KPI, Q3 off-pace / good KPI, Q4 off-pace / low KPI. Explicit OVER is a higher-priority re-pacing action; invalid measurement and breached safety requirements override all.
- CTV has no enforceable display viewability minimum; verification thresholds from signed workbook. Zero denominator returns `N/A` and cannot be interpreted as success or zero cost.
- Any replay date must fall between flight start and the dataset's frozen as-of date. Change-history evidence is filtered to events recorded no later than that date.
- Source report totals/footers excluded from analytics. A source validation warning is exposed to operators; no silent mismatch correction.
- Approved proposals can mutate **only versioned local simulation state**, never a live advertising API.
