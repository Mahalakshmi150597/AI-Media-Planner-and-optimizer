# Evaluation and quality plan

## Executed local checks

- Deterministic budget allocator: exact cents, eligible and excluded channels, cap bounds, conflicting constraints and 1-cent edge case.
- Goal-sensitive channel mix (conversions, traffic, reach) evaluated with hypothetical objective weights.
- Honest data handling: unit correctness, zero divisor, missing denominators, mixed currency rejection, duplicate daily row rejection and flight date validation.
- Service workflow: read/write authorization, workspace isolation, independent reviewer, rejection preserving plan, stale approval, double decision, plan lock after performance.
- API: demo token required, planner/reviewer separation, CSV negative cases, export content and no `X-Demo-Role` bypass.
- Mock-browser smoke: CSS/JS renders overview, planning, performance, optimization and audit screens without page errors; API responses were mocked, so this is not a real network E2E test.

### Reproducible sample observations

`python -m scripts.export_demo_evidence` regenerates:

- `fixtures/SYNTHETIC_DEMO_campaign_brief.json`
- `fixtures/SYNTHETIC_DEMO_performance.csv`
- `evidence/sample_plan.json`
- `evidence/sample_optimization.json`
- `evidence/demo_metrics.json`

The synthetic input budget is $100,000. The recommended mix and fair-share comparator are evaluated with the SAME hypothetical response rates, not real campaign outcomes. The fixture contains 40 daily rows, 8 dates and 5 channels. Known labelled deviations include CTV overpacing and Social underpacing. No business-lift claim is appropriate.

## Baseline and uncertainty

- **Baseline:** a constraints-feasible fair-share allocation, not an existing approved client plan.
- **Projection:** simple CPM→impressions, CTR→clicks, CVR→conversions calculation. No calibrated uncertainty. A ±25% band is illustrative scenario sensitivity only.
- **Observed:** raw supplied or explicitly synthetic campaign performance; linear expected pacing is a comparator. Differences are not causal identification.
- **Optimization:** bounded reallocation of remaining budget with conservative quality shrinkage; evidence type is labelled.

## Proposed release gates (not official judging weights)

| Gate | Target | Current result |
|---|---|---|
| Official P0 functions | 100% locally demonstrable | Core implemented; no real planning references |
| Unit/service/API tests | all pass | Passed 31 / 31 |
| Browser E2E | all critical journeys pass | Mocked UI 5/5; real browser network E2E not run |
| Domain rule coverage | ≥80% | 90% of `backend/engine.py` measured with pytest-cov; not whole application |
| Critical/high security findings | 0 unresolved | No formal audit/scanning; UNKNOWN |
| AWS `sam validate --lint`, build, deploy | pass | NOT RUN |
| AWS Cognito/Dynamo/Bedrock staging | live tested | NOT VERIFIED |
| Performance & accessibility | benchmark/load/AA audit | NOT RUN |
| Production approval | formal human sign-off | NO-GO |

## Risks to evaluate next

DynamoDB 400 KB limit, uploaded CSV malware scanning, proper supply and market reference data, browser responsiveness on diverse devices, actual Cognito token transport, duplicate requests under high concurrency, potentially unbounded use of the Bedrock narrative endpoint, cost alarms and CloudFront caching/security header behavior. These are identified issues, not hidden defects.
