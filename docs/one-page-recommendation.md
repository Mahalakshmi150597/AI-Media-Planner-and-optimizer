# MediaPilot — One-page NXT24 N1 recommendation

## Problem
Media planners spend time translating client briefs into feasible channel budgets and reconciling differences when campaign delivery changes. Manual spreadsheets can obscure assumptions, data provenance and decision authority. An unconstrained AI recommendation can violate budget caps or imply projected KPIs are guaranteed outcomes.

## Proposed solution
**MediaPilot** is a media decision-support workspace. A planner submits goals, audience, markets, dates, budget and channel limits. Deterministic rules calculate an exact-cents mix and a comparable baseline, while the interface makes hypothetical reference assumptions explicit. Imported daily performance is checked against the approved plan and linear expected pacing. The product drafts an evidence-linked reallocation of only the remaining budget for a different authorized reviewer to approve or reject.

## Current demonstrable result
The local code runs the full brief→plan→replay→draft→review→audit workflow using **clearly synthetic** $100,000 sample data, 40 synthetic performance rows and controlled test scenarios. Local Python API/service/engine checks pass; UI rendering has been smoke-tested with mocked API data. No live media platform updates are possible.

## Business impact — proposed, not claimed
- **Control:** exact budget reconciliation, min/max limits, version checks and independent reviewer.
- **Speed:** more structured media mix creation and variance review — savings must be measured against real manual processes before an ROI claim.
- **Quality:** evidence labels help distinguish actual observations from hypothetical projections.
- **Transparency:** audit trail of changes and decisions, with exportable plans and scenario comparisons.

A suggested pilot ROI formula is `(manual minutes per campaign – assisted minutes) × campaign volume × validated labour rate – AWS incremental running cost`. All variables require real measurement.

## Limitations
Only USD and five example channels are built in. Current planning parameters are illustrative; uncertainty intervals are not calibrated, and performance differences cannot prove causes. Bedrock is an optional code path and has not been used with live AWS credentials. AWS/SAM deployment, penetration testing, formal accessibility and real data validation remain outstanding.

## Recommendation / next step
Pilot on **approved and anonymized** campaign datasets; obtain AWS deployment approval and expert review; validate planning references and predictions against historical outcomes; run full security, UX and reliability checks; integrate with live campaign platforms only after strong reviewer controls and audited service permissions are proven.
