# Security / privacy threat model and control status

**Security classification:** development / synthetic demonstration. NOT production-approved.

| Threat | Implemented mitigation | Outstanding verification / concern |
|---|---|---|
| Unauthenticated / unauthorized calls | API auth dependency and role checks in `Service`; AWS JWT authorizer configured in SAM | AWS JWT + Cognito flow not live-tested; no pen test |
| Cross-workspace record guessing | Read/list/save include workspace comparison | DynamoDB multi-tenant boundary needs staging negative tests |
| Planner approving own proposal | Four-eyes reviewer/author identity check | Reviewer identity governance is the customer's responsibility |
| Stale / duplicate approval | Revision CAS, status and plan-version checks; returns 409 | Add explicit idempotency key store for distributed retries |
| Malicious uploaded CSV | UTF-8 only, max size 1 MB, Pydantic row validation, no Excel evaluation, accepted channel IDs, currency and date checks | Add malware scanner and separate encrypted S3 quarantine for production |
| XSS and string injection | `esc()` escapes API-supplied text; no `eval`; CSP in local server and CloudFront policy | Full DAST and DOM fuzzing not performed |
| Secrets leaked to clients | No AWS credentials in JS; OAuth public client with PKCE; IAM role on Lambda | Audit CloudWatch log redaction / potential provider errors in AWS |
| Prompt injection / model output | LLM receives bounded numeric summaries; no tools or privileged side effects; AI narrative clearly unverified | More adversarial injection testing with actual Bedrock model needed |
| Data hallucination | Deterministic arithmetic and evidence IDs; observed/projected/synthetic labels; model used only for prose | Model narrative may still invent claims and needs reviewer validation |
| Server-side request forgery | No arbitrary URL import or shell/network model tools | Maintain deny-by-default for future integrations |
| Denial of wallet / runaway costs | API Gateway default rate and burst throttling proposed; DynamoDB on demand; optional Bedrock scoped to specific ARN | AWS Budgets alerts must be set in account, not hard cost caps; token budgets and quota need pilot |
| Weak local login | Demo session tokens randomly generated in memory; server loopback-only and no proxy headers; AWS mode cannot issue demo session | Anyone with local machine access can issue demo roles. Never expose local-demo publicly |
| Sensitive logs | API errors hide raw Bedrock failures; normal logs do not include bearer tokens | Formal log audit, retention and DLP still required |
| Large DynamoDB items | 300 KB guard before create/update | Move records to S3 for real usage and establish retention policies |

**Data policy:** Use synthetic demo data until the owner has verified lawful access to campaign and advertiser datasets. Do not upload real client data to unapproved services, public repositories or third-party models. Require the account owner's approval for AWS spend and deployment.

**Gates not yet met:** No AWS IAM deployment verification; no `sam validate --lint`; no dependency audit/SAST/DAST; no measured load tests; no WCAG AA audit; no backup-restore test in AWS; no production data processing agreement. These must be completed before a GO decision.

**Proposed pre-production checks:** dependency audit (`pip-audit`), static scan (`bandit`/`semgrep`), IaC scan (`checkov`/`cfn-lint`), JWT bypass/cross-workspace/stale approval tests in staging, CloudFront CSP test, scanner on uploaded files, AWS Config/CloudTrail/CloudWatch review, KMS key ownership and tested restore. Do not run a security scan on systems you do not own or lack permission to test.
