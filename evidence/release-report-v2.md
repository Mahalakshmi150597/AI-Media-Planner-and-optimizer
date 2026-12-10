# MediaPilot 2.0 — measured release report

**Date:** 2026-12-10 (local build session)  
**Verdict:** **LOCAL DEMO READY / AWS STAGING NOT VERIFIED / PRODUCTION NO-GO**

## Scope completed

- Source-backed N1/CH031 DV360 cockpit with all 30 fictional campaigns, 10 markets and 9 native currencies.
- Signed workbook/IO read-only import, SDF-like snapshots, 12 daily report families, checksum-safe prepared ZIP with **no** runtime answer-key entries.
- Stable-ID, source-currency, as-of-dated, cumulative spend and three-day KPI computation. Campaign portfolio, source viewer, line timeline replay, dimensions, change log and EOC.
- Four-quadrant classification plus separately prioritised invalid/tracking, overpacing and measured quality guardrails; independently evaluated against synthetic source labels.
- Versioned planner proposals, simulation-only approvals, named role route, independent actor, optimistic concurrency, same-IO budget conservation and locked spent funds; no external advertising API write connectors.
- Optional Bedrock-drafted summary with restricted input and deterministic fallback; local mode does **not** invoke a model.
- Older hypothetical Social/Search/CTV/Display/Audio planner preserved in a separate route.

## Executed checks

| Check | Actual outcome |
|---|---|
| Python `pytest -q` | **48 PASSED** |
| Offline answer-key evaluator (original ZIP, outside runtime) | **2,357/2,357 quadrant labels correct**, **2,357/2,357 primary KPI statuses correct** |
| Pacing status, corrected normalized source labels | **2,357/2,357** |
| Viewability guardrail labels | **2,357/2,357** |
| IVT breach labels | **2,355/2,357** (two disagreements) |
| Brand-unsafe breach labels | **2,355/2,357** (two disagreements) |
| Data-quality labels | **2,356/2,357** (one disagreement) |
| Critical source-contract validations | **30/30 campaigns pass; 0 critical failures** |
| Secondary reconciliation checks | **15 warnings across DS05, DS13, DS28** (5 each). NOT waived or hidden. |
| Chromium rendered UI smoke using real FastAPI TestClient handlers via bridge | **PASSED**: portfolio, DS14, replay, evidence, approval, audit. Zero JS errors. |
| Node.js JS syntax | `node --check` for both cockpit and legacy UI: **PASSED** |
| Python AWS Lambda code bundling | `python -m scripts.build_aws_bundle`: **PASSED**, includes sanitized runtime ZIP |
| Real Chromium HTTP navigation to `127.0.0.1` | **NOT VERIFIED**: browser blocked direct localhost by environment administrator |
| AWS SAM validate/build/deploy, real Cognito and DynamoDB | **NOT RUN**: no SAM CLI or authorized cloud access |
| Live Bedrock model invocation | **NOT RUN**: no configured model/account; deterministic fallback used |
| `pip-audit`, Bandit/Semgrep, WAF/DAST, security pen test | **NOT RUN**: tools or authorized test targets unavailable |
| Full accessibility audit, load test, cost/latency benchmark, actual customer research | **NOT RUN** |

## Reproduce

```bash
python -m pytest -q
python -m scripts.smoke_dv360_browser_bridge
node --check frontend/assets/dv360.js
node --check frontend/assets/app.js
python -m scripts.build_aws_bundle
python -m scripts.evaluate_ch031 "/path/to/original-DV360-ZIP" > evidence/ch031_blind_evaluation.json
```

## Follow-up risks (not misrepresented as completed)

1. False alerts: 2 IVT and 2 brand-safety disagreements plus one quality-label disagreement against synthetic key. Investigate exact cutoff/denominator details with authorized source owners; thresholds/labels are scenario-specific.
2. Secondary report reconciliation: three campaigns have 15 aggregate detail warnings. The app intentionally relies on the signed IO and Standard report, and keeps dimension-breakdown warnings visible; do not promise perfect source reconciliation.
3. Pre-launch scenario rates/response curves are hypothetical. No calibrated incrementality, forecast intervals, ad-platform supply evidence or actual Social/Search historical conversions are provided.
4. No real AWS region/service/quota/model permissions verified; secure IaC requires review, Cognito user/role provisioning and billing control approval.
5. No security certification or production signoff. Synthetic/demo-only authentication must never be exposed to the public internet. Multi-tenant tests and privacy controls need organization review.
6. Historical line-item changes are evidence, not approvals from this app. Simulated application has no live effects. End-of-campaign performance is not independent CM360 or billing reconciliation.

**Judging claim:** This is a locally demonstrated software prototype with AWS-first source and deployment guidance. It does not yet qualify for an evidenced AWS deployment bonus. Actual competition eligibility, any official scoring weights, real-world lift and final production permission are external to this report.
