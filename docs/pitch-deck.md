# NXT24 N1 Pitch Deck — slide-ready copy

## 1 — One line
**MediaPilot**: evidence-led campaign planning and optimization, controlled by humans.

*Visual:* screenshot of `evidence/ui-overview.png`.

## 2 — The problem
Media budgets and planning assumptions sit across spreadsheets, channel dashboards and review threads. Manual reconciliation can hide inconsistencies; unconstrained AI proposals can obscure the gap between observed and projected outcomes.

## 3 — Our solution
One workflow: capture approved brief → validate channel constraints → recommend a channel mix → examine delivery shifts → draft remaining-budget adjustments → independent approval → audit.

*Visual:* screenshot of `evidence/ui-planning.png`.

## 4 — Architecture
CloudFront/S3 browser + Cognito JWT → API Gateway → Lambda/FastAPI → DynamoDB. Deterministic domain engine owns money, policy and writes. Optional Bedrock drafts source-grounded narratives, never direct changes. Local prototype uses SQLite.

## 5 — Demonstrated experience
A synthetic $100K media brief produces exact-budget allocations; 40 daily observations surface labelled deviations; a reviewer-controlled approval updates a simulated plan version.

*Visual:* screenshots of performance and optimization pages.

## 6 — Trust is designed in
Explicit assumption labels, zero invented actual KPIs, excluded-channel rejection, lock of already-spent dollars, role checks, stale revisions, four-eyes approval and audit. There is no live ad-platform write path.

## 7 — Value, with honest measurement
Potential: less spreadsheet preparation and more reviewable recommendations. Real productivity and quality changes must be measured in a client-approved pilot, then costed against cloud spend and reviewer time.

## 8 — Next steps / ask
AWS staging deployment with expert guidance → use approved anonymized planning references → test security, accessibility and load → validate observed outcomes against baseline → controlled integration and pilot ownership.

**Disclose:** AWS deployment and security audit have not yet been verified. Hypothetical predictions are not customer results. Official judging criteria beyond the supplied challenge and mentioned AWS incentive are unknown.
