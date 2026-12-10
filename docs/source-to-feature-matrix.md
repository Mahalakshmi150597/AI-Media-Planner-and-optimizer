# Official CH031 requirement → software → evidence

| Requirement | Implementation | Validation | Limitations |
|---|---|---|---|
| Brief intake with objectives, market, budget and constraints | Existing cross-platform planner + selected IO workbook in flight cockpit | `tests/test_engine.py`; `test_signed_line_budgets_reconcile` | Planner's Social/Search assumptions are illustrative; IO viewer is pre-populated from data. |
| Explainable feasible media mix | Existing allocator and scenario comparison, `backend/engine.py` | Engine constraints tests; original tests | Not a calibrated optimizer against current DV360 supply or observed Meta/Search performance. |
| Campaign performance review | 30-campaign report 01 loader, full source trace, cumulative pacing, 3-day KPI index | 2,357/2,357 quadrant and primary KPI comparison; source checks | Explanatory agreement is on synthetic keys, not causal truth. |
| Meaningful changes and contributing factors | `diagnose`: CPM/CTR comparison, changes, creative/inventory/device/geo drilldowns | DS14 Q4→Q3→Q1 and time-censored change tests | Causation not established. |
| Draft optimization proposals with supporting evidence | `DV360Workflow.draft`: conditional unspent-budget simulation proposals, risks, evidence, named reviewer | Role, idempotency, budget and source tests | Projected lift explicitly uncalibrated. No live app/API edits. |
| Human approval and history | Versioned decision room with actor role, review reason, simulation, audit | four-eyes/stale approval/cross-workspace tests | Local test persona switch is for synthetic demo only; cloud roles use Cognito. |
| Observed vs projected separation | Labels on metrics, explanations, exports; no manufactured future history | Replay-date tests; evidence data label checks | Outcome measurement not completed for proposed future action. |
| Source-provenance and assumption clarity | Evidence library and signed IO references; 30 source packs; versioned JSON export | authenticated evidence API and missing key check | Independent EOC billing/CM360 data not supplied. |
| 24-hour demo, architecture, roadmap, one-pager, deck | `docs/demo-script-v2.md`, `architecture-v2.md`, `one-page-recommendation-v2.md`, `pitch-deck-v2.md` | UI smoke screenshots and executable test scripts | Documents, not a completed PowerPoint deck or verified AWS launch. |
