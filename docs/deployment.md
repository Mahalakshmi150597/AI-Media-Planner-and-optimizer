# AWS staging deployment runbook — NOT EXECUTED

The code is designed to be deployed on AWS, but **no AWS credentials, authorized account, deployment approval or required AWS SAM CLI were available during creation**. AWS staging build/test status is NOT VERIFIED. Do not claim the +5 AWS incentive from this template alone.

## Preconditions

- Approved AWS account, IAM deployment identity, region and billing owner.
- Check availability/quotas of Cognito, CloudFront, DynamoDB, Lambda Python 3.13, API Gateway HTTP API and Bedrock model in your region.
- Ensure the identity is approved to create Cognito identity resources and CloudFormation IAM roles; do not grant blanket admin access for runtime.
- Agree on public CloudFront domain and Cognito unique domain prefix. CloudFront distribution DNS is available as a stack output; if no stable owned domain exists beforehand, make a **two-step stack update** (valid placeholder HTTPS URL first, CloudFront SiteUrl as callback second).
- Configure budget alerts separately in the AWS Billing console and application concurrency/token quotas. AWS Budgets does NOT hard-stop spending.
- Confirm data residency and PII policies. Use only synthetic demo data in staging until approved.

## Backend and infrastructure

```bash
python -m scripts.build_aws_bundle
# Requires AWS SAM CLI and credentials configured securely by your organization
sam validate --lint --template-file infra/template.yaml
sam build --template-file infra/template.yaml
sam deploy --guided --capabilities CAPABILITY_IAM \
  --parameter-overrides \
     CognitoDomainPrefix=YOUR-GLOBALLY-UNIQUE-PREFIX \
     FrontendCallbackUrl=https://YOUR-APPROVED-HTTPS-CALLBACK/
```

The second pass after reading `SiteUrl` from CloudFormation must update `FrontendCallbackUrl` to the exact CloudFront HTTPS URL ending in `/`. The sign-in callback and `config.json` redirectUri must match exactly.

The Bedrock connector is **optional**. To turn it on, supply both approved `BedrockModelId` and `BedrockInferenceResourceArn` (account/region supported and explicitly permissioned). No AI model invocation is simulated when disabled. Verify cross-region inference behavior, access and residency with AWS experts before use.

### Provision demo actors (authorized administrator only)

In Cognito, use administrative create-user and group membership to provision at least two distinct test users:

- Planner: `N1Planner`
- Reviewer: `N1Reviewer` (must be a different identity than the planner)
- Optional auditor: `N1Auditor`

Configure MFA, password policy and account lifecycle per your organization. User pools are **not** open for public registration. Keep any temporary passwords out of chat and source control.

## Frontend

```bash
./scripts/package_frontend.sh
python -m scripts.make_aws_frontend_config \
  --site-url https://YOUR_CLOUDFRONT_DOMAIN/ \
  --cognito-domain https://YOUR_PREFIX.auth.YOUR_REGION.amazoncognito.com \
  --client-id YOUR_COGNITO_APP_CLIENT_ID
aws s3 sync dist/frontend "s3://YOUR_FRONTEND_BUCKET/" --no-progress
aws cloudfront create-invalidation --distribution-id YOUR_DISTRIBUTION_ID --paths '/*'
```

Do **not** use `--delete` on the bucket without authorization. The static SPA uses OAuth authorization-code with PKCE on HTTPS. CloudFront sends `/api/*` to API Gateway, which validates tokens and forwards trusted gateway claims to the backend. All UI requests are same origin.

## Mandatory staging verification

1. `sam validate --lint` and `sam build` succeed with tested runtime dependencies.
2. HTTPS site loads without CSP errors; Cognito login returns to the correct URL and obtains an access token. Only group-assigned users are allowed.
3. Unauthenticated API calls return 401/403; attempt a workspace crossover, invalid token and authorizer bypass.
4. Planner creates a new $100K test campaign and its allocations sum to exactly $100K; infeasible channel bounds return 422.
5. Planner uploads `fixtures/SYNTHETIC_DEMO_performance.csv` after creating a matching 2026-12-01 to 2026-12-28 campaign with all five channels.
6. Reviewer rejects a draft; plan does not change. Then approve a new draft; only simulated plan changes.
7. Try stale duplicate approval, missing/invalid currency, malicious CSV, empty outputs and provider errors.
8. Verify DynamoDB data persists after Lambda restarts, table capacity alarms, CloudWatch error logging and protected frontend S3 bucket.
9. If Bedrock enabled, invoke a real model once under IAM scope and compare the AI summary against exact numeric evidence. Record AWS token usage and costs.
10. Record actual results/screenshots/latencies and obtain a human security sign-off.

## Rollback and teardown

- For rollback, redeploy a previous reviewed Lambda artifact and static frontend version; preserve the DynamoDB campaign table and required audit history.
- Because the table has `DeletionPolicy: Retain`, deleting the CloudFormation stack does **not** delete campaign data. Obtain data-owner authorization before deleting retained data.
- Do not destroy shared AWS or identity resources. Remove staging CloudFront/Cognito resources only after confirming no dependence, and verify billing cleanup.

## AWS sources

- AWS SAM HTTP API and authorizers: https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-resource-httpapi.html
- API Gateway JWT validation: https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-jwt-authorizer.html
- AWS Lambda Python runtimes: https://docs.aws.amazon.com/lambda/latest/dg/lambda-python.html
- AWS CloudFront Authorization header forwarding: https://repost.aws/knowledge-center/cloudfront-authorization-header
- AWS security pillar: https://docs.aws.amazon.com/wellarchitected/latest/security-pillar/
