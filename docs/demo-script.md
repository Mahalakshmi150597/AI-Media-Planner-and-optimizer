# Suggested 4-minute judging demonstration

This is a script, **not evidence that a live competition demo was performed**.

**0:00–0:25 — Why it matters.** “A media planner can recommend a channel mix in minutes, but is every recommendation within budget, supported by evidence and controlled by humans? MediaPilot puts the checks in the workflow.”

**0:25–1:05 — Brief to plan.** Sign in as Planner. In Media planning, show the $100,000 budget and constraints; total equals exactly $100,000, all channel shares are within limits. Export CSV. Explain that the objective-weighted heuristic is hypothetical and the fair-share comparison uses the same assumptions.

**1:05–1:45 — Performance replay.** Go to Performance. Show 40 **SYNTHETIC** daily records, observed spend, pacing baseline and two known deviations. Explain that “variance” is not proof of a cause. If demonstrating AWS Bedrock, only show a real authorized model call when actually connected; otherwise show the deterministic summary.

**1:45–2:35 — Optimization draft.** Sign in as Planner. Click Propose optimization; highlight baseline vs revised amounts, existing spend locked and evidence references. Explain that the system never directly changes a real ad account.

**2:35–3:10 — Independent approval.** Switch to Reviewer (or separate Cognito account in AWS). Enter a review reason and approve the simulation. Show that only a new plan version changes. Optional negative case: repeat approval returns an error; a planner can't approve own draft.

**3:10–3:40 — Audit and governance.** Open Audit trail; show event timestamp, reviewer and action. Cite exact rule checks. Clarify local demo session vs Cognito staging architecture.

**3:40–4:00 — Impact and roadmap.** “This prototype covers the core workflow. Measured real-world value requires a client pilot with approved data; AWS rollout and security checks are next.” Do not claim live AWS points without deployment evidence.

## Recovery

If a demo account has already approved the seed proposal, create a fresh campaign, or regenerate the synthetic local SQLite database from a copy after explicitly backing up any user-created data. Do not erase a user's current work automatically.
