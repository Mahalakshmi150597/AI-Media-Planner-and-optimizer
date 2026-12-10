# MediaPilot 2.0 architecture

```mermaid
flowchart TB
  O[Signed IO + SDF-style + report 01–12] --> I[Read-only validated source catalog]
  I --> C[Independent finance/ID/grain checks]
  C --> R[Deterministic KPI, pacing, quadrant replay]
  R --> F[Evidence-linked driver findings]
  F --> D[Draft optimization simulation]
  D --> A{Independent reviewer + revision checks}
  A -->|reject| X[Append-only audit record]
  A -->|approve| S[Versioned simulation only]
  S --> X
  F --> L[Optional bounded Bedrock explanatory draft]
  L --> U[Human reviews cited source]
```

**Local:** browser static HTML/CSS/JS → loopback FastAPI → source ZIP + SQLite; per-process demo authentication. No external advertiser API calls. The older separate cross-platform planner shares the API and persistence.

**Proposed AWS staging:** CloudFront over HTTPS serves a private S3 SPA, sends `/api/*` to API Gateway HTTP API with Cognito authorizer; Mangum adapts FastAPI to Lambda; versioned approval states stored in DynamoDB; static sanitized source ZIP is bundled into Lambda; optional Bedrock Converse narrates only a small, allowlisted, fictional evidence payload. CloudWatch auditing and budget alerts must be verified in account. Neither runtime dashboard JS nor Bedrock has an advertising-platform mutation tool.

**Trust boundaries:** browser is untrusted, source records are untrusted, model output is untrusted. Only server-side typed validation and role/tenant checks may apply simulated updates. Read paths require authentication, state writes require planner/reviewer role, optimistic revision and four-eyes enforcement. Source answer key is not bundled in Lambda or frontend.

**Scaling roadmap:** move campaign source ZIP to encrypted tenant-controlled S3 with virus scanning and async schema-verified ingestion; independent per-tenant data partitions; full versioned source lineage, paginated API; SQS/Step Functions for batch jobs; independently tested model drift; governed real API connectors read-only first, then client-approved writes; cost, identity and resilience testing; additional region-specific/legal controls.
