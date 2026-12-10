# Architecture and engineering decisions

## Main data flow

```mermaid
flowchart TD
  U[Planner / Reviewer / Auditor] --> F[Browser SPA • evidence dashboard]
  F --> A[API auth + Pydantic schema validation]
  A --> S[Service: roles, approval and version checks]
  S --> E[Deterministic optimization / KPI engine]
  S --> D[(SQLite local / DynamoDB AWS)]
  E --> S
  S --> N{Bedrock configured?}
  N -->|No| R[Rule-based explanations]
  N -->|Yes| B[Approved Bedrock model • small evidence payload]
  B --> R
  R --> F
  S -. NO live publisher .-> X[No ad-platform integration]
```

**Local trust boundary:** `127.0.0.1:8000` exposes the FastAPI service and frontend on one host. Developer-only role sessions are issued for local demo and are inaccessible on production mode. Never bind local-demo mode publicly.

**AWS trust boundary:** CloudFront distributes a private S3 site over HTTPS and proxies `/api/*` to API Gateway; Cognito JWT authorizer validates signed tokens at the gateway, and the backend re-reads only trusted gateway claims for actor roles. Every object is workspace-scoped; reviewers need the approved Cognito group. Lambda uses an IAM execution role restricted to the campaign table and optional approved Bedrock resource ARN. No client credentials are in the browser.

## Requirements-to-service architecture

| Domain | Component | Security control |
|---|---|---|
| Campaign brief | Strict `CampaignCreate` contract | limits dates, USD and sizes; validates eligible ranges |
| Media mix | `allocate`, `equal_allocation_baseline` | deterministic, exact integer cents; rejects infeasible inputs |
| Forecasts | `estimate` | labels estimates and hypothetical sensitivity intervals |
| Performance | `performance_review` | rejects invalid daily rows; linear baseline disclosed |
| Optimization | `make_optimization` | locks spent funds, enforces bounds, capped efficiency adjustments |
| Human review | `Service.decide` | reviewer role, independent identity, revision, idempotent conflict check |
| Local storage | SQLite with revision | row-level compare-and-swap; no cross-workspace read |
| AWS storage | DynamoDB `payload` + workspace GSI | conditional update, SSE, PITR, scoped IAM |
| Optional AI | `narrative.explain` → Bedrock `converse` | no chain-of-thought or side effects; evidence returned separately; result labelled draft |
| UI | Static HTML/CSS/JS | output escaped, no third-party CDN; PKCE for Cognito hosted UI |

## Optimization mathematics

1. All budget/spend is stored in **integer cents**; percentages produce hard min/max cent caps.
2. Each eligible channel starts at `max(minimum, already-spent)`. Already-spent commitments cannot be moved.
3. The remaining budget is assigned in bounded tranches using a **diminishing-returns heuristic**. Relative utility is a function of hypothetical objective weight, subjective channel quality and channel saturation. All limits are revalidated.
4. A separate constraints-feasible fair-share plan serves as a comparator. Both plans use the *same hypothetical reference rates*; differences are **not measured lift**.
5. For in-flight optimization, a shrinkage-adjusted performance multiplier is derived only if sufficient observations exist. The result is a reviewable draft. There is no real publishing capability.

The algorithm is not a guaranteed global nonlinear optimum. The included sample uses hypothetical CPM, CTR and CVR. Proper production forecasting requires authorized source data, validated response curves, uncertainty measurement, supply constraints, booked inventory, multi-touch attribution, seasonality and overlap measurement.

## Deployment architecture (planned, not yet verified)

```mermaid
flowchart TD
  H[CloudFront HTTPS] --> O[Private S3 Origin / OAC]
  H --> G[API Gateway HTTP API • JWT authorizer]
  C[Cognito Managed Login • code + PKCE] --> H
  G --> L[Lambda Python 3.13 / Mangum / FastAPI]
  L --> T[(DynamoDB campaign table)]
  L -. Optional authorized call .-> B[Amazon Bedrock]
  L --> W[CloudWatch logs and traces]
```

The supplied `infra/template.yaml` is a **candidate AWS SAM staging stack**, not a verified deployment. Its CloudFront and Cognito integration must undergo actual `sam validate`, deployment, smoke-testing and IAM/security review in the authorized AWS environment.

## Scalability roadmap

**P0 (implemented locally):** one workspace, USD, five channels, synthetic benchmarks, one campaign at a time, full-document storage, 1 MB CSV limit, 5,000 daily rows locally.

**P1:** move performance observations and uploads to private, versioned S3 and reference by checksum. DynamoDB's 400 KiB item limit prevents large campaign records; the AWS provider therefore guards against payloads over 300 KB instead of silently failing. Add S3 object malware scan, independent append-only audit log, per-client workspace configuration and explicit data residency.

**P2:** validated market-specific planning references, causal impact estimation, booked-flight integration, channel audience overlap, real DSP/Mediaocean connectors subject to explicit approvals, background ingestion jobs via SQS/Step Functions, feature flags and replayable scenario evaluation.

**P3:** multi-region DR, WAF, enterprise IAM and SSO, comprehensive observability, cost policy, dedicated security assessment and client acceptance pilots.
