# MediaPilot 2.0 — NXT24 2026 CH031

**Working offline-first AI Media Strategy & Optimization Engine prototype with all 30 fictional DV360 campaigns.** It preserves the original cross-platform *scenario planner* and adds a data-driven media intelligence, replay, evidence, review and simulation cockpit. The historical dataset is **DV360 only**; no observed Meta/Google Ads or live DSP integrations are claimed.

## Start locally (Windows / macOS / Linux)

- **Windows:** extract all files and double-click `START_HERE_WINDOWS.bat`. Requires Python 3.11+ available through `py -3`. The launcher installs pinned core packages and seeds the legacy planner.
- **macOS/Linux:** `python -m pip install -r requirements-local.txt && bash scripts/run_local.sh`.
- **Flight cockpit:** **http://127.0.0.1:8000/dv360.html** — view the portfolio, select DS14, replay a historical date, inspect evidence, generate an explanation, draft a recommendation, switch local test persona to the appropriate reviewer, approve a **simulation only**, and inspect audit history and EOC.
- **Cross-platform planner:** http://127.0.0.1:8000/ — the earlier illustrative Social/Search/CTV/Display/Audio scenario planner. Its channels and projections **are hypothetical**, not source-backed observations from the 30 DV360 campaigns.

The server binds **127.0.0.1 only**, with per-process in-memory local persona tokens. Switching persona is available **only in local-demo mode**; AWS roles are assigned by Cognito. Local personas are solely for a synthetic hackathon demonstration, **not enterprise authentication**.

## Real data lineage and evaluation

- Packaged runtime ZIP: `data/CH031_runtime_datasets.zip` contains the organizer's **30 fictional DV360 campaigns** with signed Excel IO workbooks, SDF-like settings and detailed daily reports. The private `_answer_key` directory is **absent**, by design.
- Source manifest: 10 markets, 9 currencies, 60 insertion orders, 110 lines; a frozen **as-of** date and observed history for each campaign.
- Spend and CPM/CPA use **`Revenue (Adv Currency)`** including advertiser fees, rather than `Media Cost` plus duplicated fees. IDs are strings, JPY precision is distinct, and separate grain reports are not stacked to create phantom delivery.
- All 30 campaigns passed the **critical contract/standard report checks**. Independent secondary report reconciliation produced **15 warnings** across DS05, DS13 and DS28; warnings appear in the validation API, with affected source checks retained in `evidence/ch031_data_validation.json`.
- **Held-out synthetic evaluation:** 2,357/2,357 daily quadrant and KPI-status labels matched by the deterministic rules. Viewability flag 2,357/2,357; IVT 2,355/2,357; brand-safety 2,355/2,357; data-quality 2,356/2,357. The private original data bundle is required *only to rerun* evaluator; these numbers are **not real-world model accuracy**. See `evidence/ch031_blind_evaluation.json`.
- All 30 campaigns use exactly the source as-of date for replay. Data after that date is never presented as actual.

## CH031 cockpit pages

1. **Portfolio:** 30 searchable/filterable fictional campaigns; their market, currency, objective, stage.
2. **Flight cockpit:** actual billed spend versus contracted budget, cumulative pacing, KPI index and quadrants for every line.
3. **Line explorer:** as-of daily replay, qualitative driver analysis, creative/inventory evidence, change history, quality and compliance gates, optional source-grounded narrative.
4. **Decision room:** recommendation proposals, required reviewer roles, separation of duties, optimistic concurrency, reasoned accept/reject, persistent simulated changes and audit trail. No ad-platform writes are implemented.
5. **Landing & EOC:** remaining budget, required daily spend, near-end controls and a **partial-vs-complete** source-backed report export. Independent final billing/CM360 reconciliation is out of scope without the source.
6. **Evidence library:** signed IO, report inventory and authorized original source rows.

Data quality / tracking concerns and contractual safety rules **override** any superficially favorable quadrant. A Q1/Q3 line that overpaces still requires re-pacing before scaling. Predictions lack calibrated response curves and therefore show **uncalibrated / unavailable**, not fake lift.

## Reproduce measured results

```bash
python -m pip install -r requirements-local.txt
python -m pytest -q
node --check frontend/assets/dv360.js     # optional Node.js syntax check
python -m scripts.smoke_dv360_browser_bridge
python -m scripts.build_aws_bundle
```

For the **offline private** answer-key evaluation (not for runtime deployment):

```bash
python -m scripts.evaluate_ch031 "/path/to/ORIGINAL_CH031_DV360_Synthetic_Datasets.zip" > evidence/ch031_blind_evaluation.json
```

**Browser smoke limitation:** the test successfully exercises rendered Chromium JS and actual FastAPI TestClient API handlers through a bridge; direct browser-to-localhost navigation was restricted by this sandbox. This is not live HTTP/E2E or AWS evidence.

## AWS-first staging blueprint — NOT DEPLOYED

`infra/template.yaml` provides Cognito groups, API Gateway JWT authorizer, Lambda/FastAPI, DynamoDB, private S3 CloudFront and optional least-privilege Bedrock access. `python -m scripts.build_aws_bundle` prepares `dist/lambda` including sanitized datasets. See `docs/deployment.md` for authorization, review, staging and teardown steps. No real AWS deployment or Bedrock call occurred in the provided environment; do not claim AWS points before a successful authorized deployment. SAM CLI is not installed in this environment.

## Architecture and handover

- `backend/dv360_data.py` — validated synthetic source loader, deterministic metrics/quadrants and diagnosis.
- `backend/dv360_validation.py` — per-grain source reconciliation and warning report.
- `backend/dv360_workflow.py` — role-based, revisioned human-review simulation.
- `backend/dv360_ai.py` — optional bounded Bedrock narrative or deterministic fallback.
- `backend/dv360_routes.py` — authenticated campaign and evidence API.
- `frontend/dv360.html`, `frontend/assets/dv360.{js,css}` — interactive synthetic DV360 cockpit.
- `backend/engine.py`, `backend/service.py`, `frontend/index.html` — retained hypothetical cross-platform planner.
- `tests/test_dv360.py` — source and governance regression tests; `scripts/evaluate_ch031.py` — offline held-out score.
- `docs/*-v2.md` — source inventory, assumptions, architecture, security, demo and pitch material.

## Release status

**LOCAL PROTOTYPE VERIFIED; AWS STAGING UNVERIFIED; PRODUCTION NO-GO.** Cloud smoke, independent security assessment, real account permissions, verified AWS spending controls, approved live DV360 schemas, ingestion of real Social/Search benchmarks, hardened shared-tenancy design, real advertiser permissions and actual production pilot all remain outstanding. The system is not asserted to be defect-free or production ready.
