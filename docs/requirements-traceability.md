# NXT24 N1 / CH031 — Official requirement traceability

Source: **NXT24 2026 Detailed Challenge Statements India.pdf**, pages **1–4**. The development master prompt in `docs/MASTER_PROMPT.txt` is an engineering brief, not another set of official judging criteria.

| Official must-have / feature | Implemented source | Test / proof | Status |
|---|---|---|---|
| Brief intake: objectives, audiences, markets, budgets | `backend/models.py`, `frontend/index.html`, brief UI in `frontend/assets/app.js` | Pydantic, service create, dashboard | IMPLEMENTED |
| Keep channel allocations inside budget and constraints | `backend/engine.py::check_constraints`, `allocate` | `tests/test_engine.py` exact cents, min/max, excluded and infeasible | TESTED LOCAL |
| Recommend explainable channel mix | `backend/engine.py` documented objective weights, `backend/service.py::generate_plan` | UI plan detail, scenario JSON | IMPLEMENTED · hypothesis weights only |
| Link explanations to campaign data and label assumptions | `performance_review`, `make_optimization`, source hash, `backend/narrative.py` | 40-row synthetic fixture, evidence record | IMPLEMENTED for demo, no approved real planning references |
| Separate observed and projected outcomes | `performance_review` vs `estimate`, explicit labels throughout UI | labels in JSON/export and UI; tests | TESTED LOCAL |
| Performance review: meaningful changes | `performance_review` threshold, metric math, date-grain handling | known synthetic CTV and Social deviations | TESTED LOCAL |
| Optimization drafts and evidence | `make_optimization`, `/api/.../optimize`, UI decision comparison | baseline/proposed diff and locked spent in fixtures | TESTED LOCAL |
| Require approval before changing live campaigns | `Service.decide`, stale revision / role / four-eyes checks | negative tests, audit log | TESTED LOCAL — simulation only; no live ad connectors |
| Approval history / audit | `Service.audit`, SQLite/Dynamo document store, audit UI | API test and screenshot mock | TESTED LOCAL, not immutable external audit store |
| Working prototype within 24 hours | local FastAPI + browser dashboard | local API and mocked UI checks | LOCAL PROTOTYPE DONE; no actual hackathon timing measured |
| Recommended media plan | app export CSV/JSON; `evidence/sample_plan.json` | real generated sample | GENERATED |
| Optimization recommendation | `evidence/sample_optimization.json` | real generated sample | GENERATED |
| Demo + one-page recommendation | `docs/demo-script.md`, `docs/one-page-recommendation.md` | manual walkthrough instructions | PREPARED; not rehearsed with judges |
| Source code + architecture + scalability roadmap + pitch | current repository; `docs/architecture.md`, `docs/pitch-deck.md` | file presence | PREPARED |

## Honest source-data gaps

The attached challenge describes anticipated data types — campaign performance, media brief/constraints and planning references — but does not provide actual client records. This package uses a **synthetic example**. No measured advertiser outcomes, official benchmark forecasts or client validation may be claimed.

## Controls beyond the official minimum

- Distinct planner, reviewer and auditor roles; reviewers cannot approve their own drafts.
- Optimistic revision guards and single-document atomic compare-and-swap writes.
- Immutable historical plan snapshots within the document and audited decision events.
- No ad-platform write adapter, so unauthorized live changes are not possible through this prototype.
- A constraints-feasible fair-share baseline compared using exactly the same hypothetical response model.

Not all master-prompt aspirational gates are complete. Read `evidence/release-report.md` before considering a production deployment.
