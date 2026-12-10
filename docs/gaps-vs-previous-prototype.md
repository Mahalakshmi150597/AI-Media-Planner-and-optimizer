# Upgrade from MediaPilot 1 to MediaPilot 2.0

| Concern | Previous prototype | Current upgrade |
|---|---|---|
| Data | Hand-seeded 8-day, hypothetical five-channel USD demo | 30 organized synthetic DV360 campaigns, 10 markets, 9 currencies; source workbook + 12 report families |
| Primary source | Arbitrary demo spend | Advertiser-billed DV360 revenue, referenced to signed IO |
| Classification | Generic spend/KPI anomaly table | Full as-of day replay with four-quadrant labels and priority overrides |
| Evidence | Demo observations and charts | Signed contract, report row references, change history, dimension breakouts |
| Validation | CSV schema checks | 30 signed IO reconciliations, stable key checks, source grain rules and warning report |
| AI | Optional Bedrock summary for original generic plan | Optional constrained Bedrock narrative on verified synthetic DV360 metrics; deterministic fallback |
| Controls | Planner/Reviewer simulation | Detailed campaign manager, director, Ad Ops, client lead routes; simulated changes only |
| Testing | Existing planner API/engine tests | Additional dataset-wide benchmark, 48 automated tests, rendered browser-bridge smoke |
| Deployment | Existing SAM concept | Extended Cognito roles and private runtime DV360 bundle; still not deployed |

**Not delivered yet:** genuine production DV360/Meta/Google Ads connectors; measured business lift; a validated nonlinear cross-platform response optimizer; truly live platform mutation; real multi-tenant production security review; AWS deployment & external pen test; complete independent CM360 EOC billing.
