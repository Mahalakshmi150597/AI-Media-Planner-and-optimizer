# MediaPilot N1 / CH031 — Release verification report

**Build date:** 2026-12-09  
**Release scope:** executable local hackathon prototype (not production)  
**Official statement:** NXT24 2026 Challenge N1, pages 1–4.

## Release verdict

| Target | Decision | Evidence |
|---|---|---|
| **Local demo** | **GO for prototype demonstration** | FastAPI + SQLite + synthetic fixture, tests and mocked browser render |
| **AWS staging** | **NOT VERIFIED / NO-GO pending deployment tests** | SAM, Cognito, DynamoDB, CloudFront and optional Bedrock code supplied but not deployed |
| **Real campaigns / production** | **NO-GO** | Real data, security testing, hosted identity and client approvals outstanding |

## Executed checks

1. **31 / 31** unit, service and API tests passed (`pytest`). This tests exact-budget allocation, objective variations, rejected constraints, locked spend, data validation, RBAC, stale/duplicate approval and rejection preservation.
2. **90% line coverage of `backend/engine.py`** (`pytest --cov=backend.engine`). This is coverage, not evidence of full correctness, and does not cover all backend modules.
3. `node --check frontend/assets/app.js`: passed JavaScript syntax check.
4. `python -m compileall -q backend scripts`: passed Python syntax/compilation check.
5. Mocked browser UI smoke test: **5/5** views rendered in Chromium with no page JavaScript errors. The network was mocked because this environment blocks browser localhost navigation. Screenshots in `evidence/ui-*.png` are mocked-browser renders, not proofs of a fully integrated browser journey.
6. AWS SAM YAML was parsed into an AST. **This does not substitute for `sam validate --lint`, SAM build or cloud deployment.** None were executed.
7. A real local FastAPI TestClient exercised HTTP routes, headers, request body validation, CSV upload failures, exports and approval workflows.

## Reproducible synthetic sample

- Approved demo budget: **$100,000.00**.
- Recommended plan sum: **$100,000.00**, exact integer-cent reconciliation.
- Fair-share comparator: **6,808 hypothetical conversions**.
- Objective-weighted recommended mix: **9,244 hypothetical conversions**, same hypothetical response rates. **Do not interpret as measured lift.**
- Performance replay: **40 synthetic daily rows** across five channels and eight days, recorded replay spend **$28,746.29**.
- Known replay flags: Connected TV overpacing and Paid Social underpacing against a simple linear pacing baseline.
- Draft optimization locks prior spend, stays within channel caps and requires independent approval before updating simulated data.

See `evidence/demo_metrics.json`, `evidence/sample_plan.json`, `evidence/sample_optimization.json` and `evidence/coverage-results.txt`.

## Outstanding defects, risks and validation gaps

- **Critical external evidence absent:** No organizer-supplied real campaign data or approved planning reference corpus was included with the source challenge. Synthetic assumptions cannot support validated business performance.
- **Cloud verification absent:** No AWS account, consent to provision billed resources, model permissions or deployment validation. Therefore AWS bonus points **cannot be claimed** from this build alone.
- **Security scan gaps:** No full dependency audit, SAST, DAST, infrastructure scan, formal threat-model review, third-party penetration test or incident drill.
- **UI test gap:** Browser network e2e test cannot run in this sandbox; mocked-browser screenshots are useful visual QA only.
- **Scalability gap:** DynamoDB single-item document storage is capped at 300 KB by staging guard; future large campaign data requires partitioned S3 + auditable metadata.
- **AI model gap:** Bedrock `converse` adapter is code-complete and optional but NOT invoked. No inference quality or hallucination performance has been measured.
- **Reliability gap:** No cross-region failover, load testing, p95 measurement, AWS restore testing or disaster-recovery exercise.
- **UI gap:** Accessibility best practices implemented, but WCAG 2.2 AA certification/testing was not performed.

**No assertion of zero bugs, zero vulnerabilities or production readiness is made.**

## Actions before an AWS staging GO

Secure authorization and owner-reviewed budget; run SAM lint/build/deploy; seed staging with explicitly labelled synthetic data; verify Cognito claims and user grouping; perform unauthorized/cross-tenant/replay negative tests; check CloudFront/OAC/CSP and Bedrock policy; run DAST/SAST/dependency/IaC scans; measure workload performance and cost; then document verified AWS evidence.
