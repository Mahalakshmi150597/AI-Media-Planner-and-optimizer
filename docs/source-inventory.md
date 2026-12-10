# CH031 confirmed source inventory

## Authoritative documents
- NXT24 detailed challenge statements, N1/CH031 pages 1–4: brief intake, explained media mix, performance review, evidence-linked optimization draft, approval history; budget constraints, observed-versus-projected separation, human approval before changes.
- Media Strategy & Optimization Playbook v2, 40 slides including notes: ten-stage signed-IO-to-EOC lifecycle; 90–110% pacing, normalized KPI index with 0.95 good threshold, four quadrants, source-specific metrics, quality-first investigation, USD-based approval routing and last days of flight.
- Landing the Flight 4m39s video: visual context; audio was not transcribed. No unverified narration is quoted in the app.

## Dataset runtime inventory
Original organizer package: `CH031_DV360_Synthetic_Datasets.zip`. Sanitized runtime copy: `data/CH031_runtime_datasets.zip`. Contains 30 campaigns across 10 markets, 9 currencies, 60 IOs, 110 line items; a metadata manifest and a field dictionary. Campaign-level IO workbooks each include `IO Summary`, `Insertion Orders`, `Line Items`, and `Guardrails`.

Each campaign folder contains two SDF-style CSV snapshots plus daily report files 01–12, with `08_DV360_Video.csv` optional (not every campaign uses video). Report 01: day × line, 02 Creative, 03 Inventory, 04 Device, 05 Geography, 06 Demographics, 07 IO × hour, 08 Video, 09 cumulative reach, 10 main and secondary Floodlight, 11 independent verification, 12 changes. Report rows may be followed by totals and footers, which the importer excludes from detail aggregation.

**Sensitivity and evaluation:** all campaigns are fictional. `_answer_key/daily_line_item_truth.csv` (2,357 daily line evaluations) and `_answer_key/scenario_key.csv` (30 scenarios) are excluded from runtime and frontend bundles. `scripts/evaluate_ch031.py` privately opens the *original source ZIP* only for offline evaluation.

## Integrity checks
Critical source-contract checks passed for every campaign. Three datasets (DS05, DS13, DS28) each have five secondary-grain reconciliation warnings, totaling 15. The rows are not quietly treated as perfect reconciling sources. Full checks: `evidence/ch031_data_validation.json` and `GET /api/dv360/{ds}/validation`.
