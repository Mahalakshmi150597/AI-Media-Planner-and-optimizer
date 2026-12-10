# Assumption and limitation register

1. **Demonstration data**: entirely fictional. Never infer current real clients, DV360 authorization, account IDs, targeting permissions, or available platform inventory.
2. **Frozen as-of**: set from the manifest, not current wall-clock date. Future performance is unavailable and remains blank/projection.
3. **Pacing baseline**: even flight pacing per playbook for dataset evaluation. Real client flighting overrides this when an approved schedule is supplied.
4. **Media mix**: original cross-platform planner is a separately labelled assumption-based mode; no Social/Search historical data exists here. It cannot claim empirically optimized cross-channel uplift.
5. **Causality**: driver heuristics and recorded setting changes identify plausible contributors; they do not establish impact.
6. **Volume floor**: show low conversion volumes/uncertainty. Source benchmark classifications use specified rules; deployment should adopt campaign-specific minimum sample sizes.
7. **Projection**: current source lacks calibrated response/supply curves; do not give fake incremental conversions or confidence intervals. Recommendation impact is unavailable until approved references exist.
8. **Currency**: approval thresholds in the playbook are in USD. Without approved FX, route non-USD cases conservatively to Media Director (and escalate structural changes), not an invalid numerical USD conversion.
9. **End of campaign**: platform versus CM360 and final billing reconciliation is not supplied; a full observed source flight is not proof of finalized invoicing.
10. **AWS**: infrastructure code is a deployment proposal, not tested cloud operation. IAM, budget, Cognito group assignments, Bedrock model access and regional rules require authorized verification.
11. **Source warnings**: DS05, DS13 and DS28 have secondary detail mismatches; the primary signed IO and Standard checks remain valid. See full report.
12. **Independent answer key**: held out from runtime and AI; offline evaluator uses it to assess source-defined labels, not real-world predictive accuracy.
