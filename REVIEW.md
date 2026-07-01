# LibreChat AWS CDK Deployment Plan — Review

## Overall Assessment

This is an **excellent, thorough plan** overall. It demonstrates deep knowledge of AWS CDK, the LibreChat ecosystem, FerretDB internals, and SAML/OIDC authentication flows. The architecture is well-thought-out, caveats are documented, and the cost estimate is grounded. This review focuses on closing remaining gaps and hardening the plan before implementation.

---

## Critical Issues

### 1. `PRE_TOKEN_GENERATION_CONFIG` Lambda trigger name is incorrect

**Issue**: The plan mentions "Trigger: `PRE_TOKEN_GENERATION_CONFIG`, version `V2_0`". In `aws-cdk-lib`, the correct `UserPoolOperation` is **`PRE_TOKEN_GENERATION`** (not `_CONFIG`). The `V2_0` version enables the `groupOverrideDetails` capability, which the plan relies on, but the operation constant itself is `UserPoolOperation.PRE_TOKEN_GENERATION`.

**Recommendation**: Update to `lambda_trigger = UserPoolOperation.PRE_TOKEN_GENERATION` and set the trigger event version to V2_0 via the property on the `CfnUserPoolGroup` or the Lambda trigger configuration. Verify against the CDK `UserPoolOperation` enum.

**Rationale**: Using the wrong constant will either fail synthesis or not enable `groupOverrideDetails`, breaking the entire SAML group-mapping feature.

---

### 2. Manual secrets create a deployment ordering trap

**Issue**: Three secrets (`/librechat/ferretdb/credentials`, `/librechat/rag/credentials`, `/librechat/nrp/key`) must be created manually before `cdk deploy`. This is fragile — if someone runs `cdk deploy --all` from a fresh environment, ApplicationStack will fail because the secrets don't exist, and the error message ("secret not found") is opaque.

**Recommendation**: Either:
- (a) Create these secrets inside the stack itself (with `generateSecretString` for DB credentials and a placeholder for the NRP key that must be filled post-deploy), or
- (b) Add a pre-deployment validation script that checks for secret existence and fails with a clear message before CloudFormation execution.

**Rationale**: Reduces manual steps, improves first-time deploy experience, and prevents mid-rollout failures.

---

### 3. FerretDB TLS: RDS CA bundle download assumes outbound internet access

**Issue**: The plan says the FerretDB entrypoint downloads the RDS CA bundle from `https://truststore.pki.rds.amazonaws.com/...`. ECS tasks in private subnets (no public IP, `assign_public_ip=False`) cannot reach the internet unless a NAT Gateway is used. The plan has a single NAT Gateway, so outbound HTTPS would go through it, but this adds latency to startup and a dependency on the NAT Gateway being healthy. If the NAT Gateway is in a single AZ and that AZ fails, new tasks can't start.

**Recommendation**: Bundle the RDS CA certificate into a custom FerretDB image or mount it via an EFS access point. Alternatively, use the system trust store (`/etc/ssl/certs/ca-certificates.crt`) which is already present in the Alpine image and already includes the Amazon RDS root CA for most regions.

**Rationale**: Eliminates runtime dependency and startup delay. More robust during AZ outages.

---

### 4. `AwsCustomResource` Lambda for pgvector extension has an unresolved dependency

**Issue**: The Lambda Custom Resource for `CREATE EXTENSION vector` needs to connect to Aurora on port 5432 from isolated subnets. The plan correctly identifies that the Lambda needs VPC attachment and an SG rule. However, the `AwsCustomResource` in CDK may not natively support VPC placement — you typically need a `NodejsFunction` or `PythonFunction` with `vpc` and `vpcSubnets` configured, not a raw `AwsCustomResource`.

**Recommendation**: Use a `python_lambda.PythonFunction` (or `nodejs_lambda.NodejsFunction`) inside a VPC, with `psycopg2` bundled in a Lambda layer. Use a `CustomResource` backed by this function, not `AwsCustomResource`. Set `PGVECTOR_CREATE_EXTENSION=False` on the RAG API container as planned.

**Rationale**: `AwsCustomResource` does not directly support VPC placement without extra effort. A dedicated Lambda function is the standard CDK pattern for database initialization.

---

## Important Issues

### 5. No CDK Nag / security validation included

**Issue**: The plan defines IAM policies, S3 buckets, VPC endpoints, and WAF rules but doesn't mention running `cdk-nag` during synthesis. Common security gaps that would be caught: S3 buckets don't enforce `enforce_ssl`, Aurora doesn't have `storage_encrypted` explicitly, and the task role may have overly permissive `SecretsManager:GetSecretValue` resource targets.

**Recommendation**: Add a `cdk-nag` rules pack (e.g., `AwsSolutionsChecks`) to `app.py` and document that `cdk synth` should pass security checks before deployment.

**Rationale**: Catches IAM/S3/network misconfigurations before they reach production.

---

### 6. S3 uploads bucket lacks encryption and versioning

**Issue**: The uploads bucket is described as "Block public access, presigned URL strategy" but doesn't specify server-side encryption (SSE-S3 vs SSE-KMS) or versioning. Without versioning, an accidental delete or overwrite via presigned URL is permanent.

**Recommendation**: Add `encryption=s3.BucketEncryption.S3_MANAGED` and `versioned=True` to the uploads bucket. Update the lifecycle policy accordingly (version expiration after 365 days).

**Rationale**: Data integrity and compliance best practice.

---

### 7. Cross-stack export limit risk

**Issue**: The plan uses `cfnOutput` exports for cross-stack communication. CloudFormation has a hard limit of **200 output exports per stack**. With VPC IDs, subnet IDs, SG IDs, bucket names, Aurora endpoint, Cognito IDs, and secrets ARNs all being exported, this could approach the limit, especially as the plan evolves.

**Recommendation**: Use `aws_ssm.StringParameter` (SSM Parameter Store) for cross-stack values instead of CloudFormation exports. SSM has a 10,000 parameter limit and is the recommended CDK pattern for cross-stack communication in large deployments. Alternatively, use `Stack.toJsonString()` to reduce the number of individual exports.

**Rationale**: Avoids hitting CloudFormation limits as the deployment grows.

---

### 8. `cdk deploy --all --require-approval never` in CI/CD is too permissive

**Issue**: The CI/CD job uses `--require-approval never`, which means any IAM or security-group changes are applied without review. A miscommit could open a security group to `0.0.0.0/0` and it would deploy silently.

**Recommendation**: Use `--require-approval any-change` or `--require-approval broadening` in CI/CD. If the deployment is fully automated, add a `cdk diff` step and a manual approval gate before production deployment.

**Rationale**: Security best practice. Prevents accidental security regressions.

---

### 9. Log retention policies are not defined

**Issue**: CloudWatch Logs for ECS containers, Lambda functions, and ALB access logs are mentioned but no retention policy is set. By default, CloudWatch Logs retain logs indefinitely, which will drive up costs significantly over time.

**Recommendation**: Set `log_retention=logs.RetentionDays.SIX_MONTHS` (or appropriate duration) on all log groups. For ALB access logs in S3, add a lifecycle transition to Glacier after 90 days and deletion after 365 days.

**Rationale**: Prevents unbounded log cost growth.

---

### 10. Aurora backup window overlaps with potential maintenance

**Issue**: Backup window is set to `03:00-04:00 UTC`. If the AWS-default maintenance window also hits this time (which is often the case for Aurora), backups could be delayed or the instance could be unavailable during maintenance.

**Recommendation**: Explicitly set `preferred_maintenance_window` to a non-overlapping time (e.g., `sun:05:00-sun:06:00`). Note which timezone (UTC by default) in comments.

**Rationale**: Avoids backup/maintenance contention. Clarifies intent.

---

## Minor / Nice-to-Have Improvements

### 11. `cdk bootstrap` in deployment steps should mention multi-region

**Issue**: Step 1 boots CDK with `cdk bootstrap aws://ACCOUNT-NUMBER/{BEDROCK_REGION}`. If stacks deploy in different regions, bootstrap must exist in all target regions.

**Recommendation**: Document that bootstrap must run in every region where stacks will be deployed.

**Rationale**: Avoids confusing "CDK Toolkit stack not found" errors.

---

### 12. No test framework or test instructions

**Issue**: The project layout includes a `tests/` directory but no test framework (pytest, CDK assertions) is specified or documented.

**Recommendation**: Add `pytest` and `aws-cdk-lib/assertions` to `requirements.txt`. Include CDK snapshot tests with assertions. Document how to run tests.

**Rationale**: CDK infrastructure changes should be testable without deployment.

---

### 13. Health check endpoint for LibreChat should be more robust

**Issue**: Health check is `GET /` on port 3080. A simple `GET /` may succeed even when the application is in a broken state.

**Recommendation**: Use a dedicated health endpoint like `GET /api/health` (if LibreChat exposes one) that verifies database and Redis connections.

**Rationale**: Prevents the ALB from routing traffic to unhealthy containers.

---

### 14. RAG API image tag `-dev-lite` needs a pinned version

**Issue**: The RAG API uses `registry.librechat.ai/danny-avila/librechat-rag-api-dev-lite:latest`. Using `:latest` in production is risky.

**Recommendation**: Pin to a specific digest (`sha256:...`) or create a tracking issue to set a versioned tag once one is published.

**Rationale**: Reproducible deployments. Prevents unexpected breakage.

---

### 15. OIDC session secret rotation should be documented

**Issue**: The OpenID session secret is stored in Secrets Manager. If rotated, all active LibreChat sessions will be invalidated.

**Recommendation**: Document this trade-off and note whether LibreChat supports multiple valid session secrets.

**Rationale**: Operational transparency. Avoids surprise logouts during secret rotation.

---

### 16. CloudWatch dashboard for operational visibility

**Issue**: Individual alarms are defined, but there's no CloudWatch dashboard aggregating all key metrics.

**Recommendation**: Add a `cloudwatch.Dashboard` with widgets for ECS CPU/Memory, Aurora ACU/Connections, ALB request count/5xx, WAF blocked requests, and task count.

**Rationale**: Makes it easy to triage issues during an incident.

---

### 17. `ALLOW_REGISTRATION=false` interaction with OIDC auto-provisioning

**Issue**: Setting `ALLOW_REGISTRATION=false` may prevent first-time OIDC federated users from being auto-provisioned in LibreChat.

**Recommendation**: Add a verification step to the post-deploy checklist to test first-time SAML user auto-provisioning.

**Rationale**: Prevents "first user can't log in" scenario discovered in production.

---

### 18. Missing `cdk context` usage for configuration

**Issue**: Settings are managed via environment variables. CDK has a built-in context mechanism that is more idiomatic.

**Recommendation**: Add a `cdk.json` context section with default values. Support per-environment overrides via `cdk deploy --context key=value`.

**Rationale**: Leverages CDK-native configuration. Enables environment-specific deployments without shell environment hacks.

---

## Questions for Clarification

1. **Bedrock VPC endpoint region**: The plan constructs the endpoint via `Stack.of(self).region`. Is Bedrock Runtime always in the same region as the ECS task? If Sonnet 4.5 is only available in a different region, the VPC endpoint won't help. Document this cross-region scenario if applicable.

2. **`idp_initiated` SAML login**: Is this a post-deployment manual config change, or should it be wired into the AuthStack infrastructure? Clarify in the deployment steps.

3. **FerretDB container health check**: Does the FerretDB image expose a Docker `HEALTHCHECK` instruction, or does the ECS task definition need a container-level health check configured? Clarify the implementation.

4. **NRP token rotation**: Does the NRP portal support key rotation? If a key is compromised, how is it revoked?

---

## Summary of Action Items

| # | Severity | Area | Action |
|---|---|---|---|
| 1 | **Critical** | AuthStack | Fix `PRE_TOKEN_GENERATION_CONFIG` to `PRE_TOKEN_GENERATION` |
| 2 | **Critical** | Deployment | Eliminate manual secret creation or add pre-deploy validation |
| 3 | **Critical** | ApplicationStack | Bundle RDS CA into image instead of downloading at startup |
| 4 | **Critical** | DatabaseStack | Use dedicated Lambda function for pgvector, not raw `AwsCustomResource` |
| 5 | **Important** | App-wide | Add `cdk-nag` security validation |
| 6 | **Important** | NetworkStack | Add S3 encryption and versioning |
| 7 | **Important** | App-wide | Migrate from `cfnOutput` to SSM Parameter Store for cross-stack refs |
| 8 | **Important** | CI/CD | Change `--require-approval never` to `any-change` |
| 9 | **Important** | App-wide | Set log retention policies on all log groups |
| 10 | **Important** | DatabaseStack | Set non-overlapping maintenance window |
| 11 | **Minor** | Deployment | Document multi-region bootstrap requirement |
| 12 | **Minor** | Tests | Add test framework and snapshot tests |
| 13 | **Minor** | ApplicationStack | Use deeper health check endpoint |
| 14 | **Minor** | ApplicationStack | Pin RAG API image to digest |
| 15 | **Minor** | ApplicationStack | Document OIDC session secret rotation impact |
| 16 | **Minor** | Monitoring | Add CloudWatch dashboard |
| 17 | **Minor** | ApplicationStack | Verify `ALLOW_REGISTRATION=false` with OIDC auto-provisioning |
| 18 | **Minor** | Config | Use CDK context mechanism for settings |

---

*Review generated from analysis of PLAN.md on 2026-07-01.*
