# Plan Review: LibreChat AWS CDK Deployment Plan

> **Review Date:** 2026-07-01
> **Plan Reviewed:** `PLAN.md`
> **Reviewer:** Plan Reviewer Agent

---

## Overall Assessment

This is an **exceptionally well-researched and thorough** deployment plan. The author clearly has deep knowledge of LibreChat internals, FerretDB compatibility, CDK patterns, and AWS cost optimization. The architecture is well-reasoned (sidecar pattern, single NAT Gateway, schema isolation, VPC endpoints), and the caveats section demonstrates real operational experience. The review below focuses on gaps and refinements to move this from a solid design doc to a production-ready implementation blueprint.

---

## Critical Issues

### 1. Redis is missing — the plan calls it a dependency but doesn't deploy it

**Issue:** Caveat #2 states: *"Real-time AI response streaming uses SSE + Redis pub/sub."* Redis is also commonly used in LibreChat for session store and multi-task coordination. Yet there is no Redis resource anywhere in the plan — no ElastiCache, no sidecar Redis container, no MemoryDB. Without Redis:

- Streaming across multiple ECS tasks will be unreliable (SSE pub/sub breaks without a shared backplane)
- Session stickiness won't work properly at scale
- Rate limiting and job queues may fail

**Recommendation:** Add Redis to the architecture. Two options:

- **Low-cost:** Run Redis as a fourth sidecar in the same task (single-node, no persistence needed, ~100 MB RAM). Works for single-task deployments but won't help multi-task scaling.
- **Production:** Add an ElastiCache Serverless Redis cluster (pay-per-usage, auto-scales, ~$15–30/mo at low usage). Add it to the DatabaseStack or create a new `CacheStack`.

If the plan targets only single-task deployments, document that constraint explicitly.

---

### 2. FerretDB → Aurora connection lacks TLS, but the plan says "No TLS required for localhost loopback"

**Issue:** The plan states *"No TLS required for localhost loopback"* under FerretDB config. But FerretDB connects to Aurora over the *network* (via the Aurora endpoint), not localhost. The Aurora endpoint resolves to a private IP across the VPC. While it is within the VPC, AWS recommends encrypting database connections in transit — especially for a production workload containing user credentials and AI conversation history.

**Recommendation:** Enable TLS on the FerretDB → Aurora connection:

- Set `FERRETDB_POSTGRESQL_URL=postgres://...?sslmode=require`
- Ensure the Aurora cluster has `rds.force_ssl` parameter set
- The FerretDB sidecar will need the RDS CA bundle (can bundle it into the custom entrypoint)

**Rationale:** Sending database credentials and conversation data in plaintext over the wire violates security best practices. This is a simple fix with no performance impact inside the same VPC.

---

### 3. All container images use `:latest` tags

**Issue:** All three containers pin to `:latest`:

- `ghcr.io/danny-avila/librechat:latest`
- `ghcr.io/ferretdb/ferretdb:latest`
- `registry.librechat.ai/danny-avila/librechat-rag-api-dev-lite:latest`

A `:latest` tag changes on every push. Redeploying the ApplicationStack (even for an unrelated change) can silently pull a new version that introduces breaking changes.

**Recommendation:** Pin to specific version tags:

- LibreChat: `ghcr.io/danny-avila/librechat:v1.2.3` (or the current stable release)
- FerretDB: `ghcr.io/ferretdb/ferretdb:2.7.0` (as mentioned in caveat #1)
- RAG API: Check the registry for a versioned tag. If only `-dev-lite` exists, add a note explaining the risk and the path to a pinned version.

**Rationale:** Reproducible deployments. A `:latest` pull during auto-scaling or spot recovery could deploy an untested version.

---

### 4. No container dependency ordering or readiness checks

**Issue:** The three sidecars share one task definition. If LibreChat starts before FerretDB is ready, it will fail to connect to MongoDB (error flooding logs, possible crash-loop). The RAG API also needs Aurora to be accepting connections before it can serve. There is no `depends_on` or health-check-based startup ordering.

**Recommendation:** Add container-level dependency in the task definition:

- **LibreChat** depends on **FerretDB** being healthy (port 27017 accepting connections)
- Use ECS's container dependency in CDK: `container.add_container_dependencies(...)` with `condition=ContainerDependencyCondition.HEALTHY`
- For FerretDB, add a health check command (e.g., `pg_isready` against Aurora via the FerretDB container)
- For LibreChat's entrypoint, add a retry loop: "wait for FerretDB on localhost:27017, then start"
- For the RAG API, include a startup retry with exponential backoff for the Aurora connection

**Rationale:** Prevents crash-loops on deploy and during task replacement, reducing deploy time and log noise.

---

## Important Issues

### 5. Cross-stack references are unspecified

**Issue:** The plan defines 3 stacks with `NetworkStack → DatabaseStack → ApplicationStack` dependencies but doesn't specify *how* values flow between them. For example:

- ApplicationStack needs the Aurora cluster endpoint, port, and security group
- ApplicationStack needs the S3 bucket names
- DatabaseStack needs the VPC and isolated subnets from NetworkStack
- The FerretDB connection string must be constructed from the Aurora endpoint + secret dynamically

**Recommendation:** Specify the cross-stack mechanism:

- Use CDK `Stack` exports (`cfnOutput` with `exportName`) for simple values
- Use `ec2.Vpc.fromLookup(...)` or `ec2.Vpc.fromVpcAttributes(...)` for the VPC
- Use `IConnection` / security group imports for SG references
- For the FerretDB connection string, use a Custom Resource or token substitution in the task definition (e.g., `Fn.join` with `Ref` to the cluster endpoint attribute)
- Document this dependency chain in a "Cross-Stack Communication" section

**Rationale:** Ambiguity here will cause runtime failures when the plan gets implemented. The connection string construction is especially tricky.

---

### 6. Missing CDK configuration strategy

**Issue:** The plan references `librechat_cdk/config/settings.py` (deployment step #3) but doesn't define what settings go there. Hardcoded values like `10.0.0.0/16`, `us-east-1`, `2.0–8 ACU` appear throughout. There is no mechanism to customize for different environments (dev/staging/prod) or accounts.

**Recommendation:** Define a `settings.py` schema in the plan:

```python
# Required
DOMAIN_NAME: str         # e.g., "chat.example.com"
HOSTED_ZONE_ID: str      # Route53 zone ID

# Optional with defaults
VPC_CIDR: str = "10.0.0.0/16"
AURORA_MIN_ACU: int = 2
AURORA_MAX_ACU: int = 8
ECS_CPU: int = 2048
ECS_MEMORY: int = 4096
ECS_MIN_TASKS: int = 2
ECS_MAX_TASKS: int = 10
BEDROCK_REGION: str = "us-east-1"
```

Also specify whether this is loaded via `cdk.json` context, environment variables, or a Python config class.

**Rationale:** Without this, every environment change requires editing stack code. The plan becomes non-portable.

---

### 7. No Aurora backup, retention, or deletion protection

**Issue:** The DatabaseStack defines an Aurora cluster but doesn't mention:

- Backup retention period (default is 1 day for Serverless — may be too short)
- Deletion protection (critical — accidental `cdk destroy` would wipe the database)
- Preferred backup window
- CloudWatch export / Performance Insights

**Recommendation:** Add to the DatabaseStack:

```python
cluster = rds.DatabaseCluster(
    ...
    backup_retention=Duration.days(35),
    deletion_protection=True,
    preferred_backup_window="03:00-04:00",
    enable_performance_insights=True,
)
```

Add a note in Deployment Steps about how to safely tear down (disable deletion protection first, take final snapshot).

**Rationale:** Losing the Aurora cluster (e.g., accidental `cdk destroy` or a stack update failure) means losing all LibreChat data and AI conversation history. This is a single point of failure with no recovery path.

---

### 8. RAG API credentials and schema setup are underspecified

**Issue:** The plan creates a `ferretdb` PG user limited to the `documentdb_data` schema. But the RAG API also connects to Aurora PG. What user does it use? Does it use the Aurora master credentials? What about schema creation — does the `public` schema need explicit setup? Who creates the pgvector extension tables?

**Recommendation:** Add a dedicated RAG API database user:

- Secret: `/librechat/rag/credentials` with a user limited to `public` schema, `SELECT/INSERT/UPDATE/DELETE` on vector tables
- Include a Lambda Custom Resource (or init container) to:
  1. Create the `rag` schema (or use `public`)
  2. Create the user and grant permissions
  3. Create any required pgvector tables (or document that RAG API creates them at startup)
- Document that the RAG API `POSTGRES_USER` secret is distinct from FerretDB's

**Rationale:** Sharing the Aurora master credentials with the application is a security anti-pattern. Least-privilege separation between FerretDB and RAG API prevents one compromised component from reading the other's data.

---

### 9. Missing CloudWatch alarms and monitoring

**Issue:** The plan enables Container Insights on ECS but doesn't define any alarms:

- ECS CPU/memory approaching 80%
- Aurora scaling to high ACU (cost blowout signal)
- 5xx errors from ALB
- WAF blocked requests spike (possible attack)
- Task count hitting max (capacity risk)

**Recommendation:** Define a minimum set of recommended alarms and include an optional "Monitoring" section:

| Alarm | Metric | Threshold | Action |
|---|---|---|---|
| ECS CPU High | `ECS/Service CPUUtilization` | >80% for 5 min | SNS → Email |
| Aurora ACU High | `RDS/ServerlessDatabaseCapacity` | >6 for 10 min | SNS → Email |
| ALB 5xx Spike | `AWS/ApplicationELB/HTTPCode_Target_5XX_Count` | >10 in 5 min | SNS → Email |
| WAF Blocked | `AWS/WAFV2/BlockedRequests` | >100 in 5 min | SNS → Email |
| Task Count Maxed | ECS desired vs max comparison | desired == max | Investigate |

**Rationale:** Without monitoring, the team won't know when Aurora is scaling up to 8 ACU (cost), WAF is blocking legitimate traffic, or ECS is hitting the 10-task limit. This is an operational blind spot.

---

### 10. Missing details on the custom entrypoint script

**Issue:** The plan says *"Custom entrypoint generates `/app/librechat.yaml`"* but doesn't specify:

- What generates this entrypoint? A custom Dockerfile? A wrapper script in the task definition?
- How are S3 bucket values injected into the YAML at runtime?
- How is the Bedrock model list structured?
- What happens if `librechat.yaml` generation fails?

**Recommendation:** Either:

a) Provide a skeleton of the entrypoint script in the plan (e.g., a bash script that uses `envsubst` or `jq` to template the config)
b) Move the configuration to environment variables that LibreChat natively supports
c) Use ECS `entryPoint` and `command` overrides to call a config generator

At minimum, document where this script lives (in a config bucket? baked into an image? alongside the CDK?) and what it renders.

**Rationale:** The config generation is the glue that makes the container work with the infrastructure. Leaving it as an unspecified detail will cause significant implementation friction.

---

### 11. No CI/CD strategy for ongoing updates

**Issue:** The deployment steps only cover initial deployment. Updates (LibreChat version bumps, CDK stack changes, settings changes) are not addressed. The `:latest` tag issue compounds this — without CI/CD, every update is a manual `cdk deploy` with unknown image versions.

**Recommendation:** Add a recommended CI/CD approach:

- **Minimum:** Document `cdk deploy LibreChatApplication --hotswap` for fast container-only updates
- **Better:** Add a GitHub Actions workflow (or CodePipeline) that runs `cdk synth` on PR and `cdk deploy` on merge to main
- Reference the [`cdk-pipelines`](https://docs.aws.amazon.com/cdk/v2/guide/cdk_pipeline.html) module

**Rationale:** Without CI/CD, the plan commits the team to SSH-and-`cdk-deploy` operations, which are error-prone and non-auditable.

---

### 12. Resource contention risks at peak load

**Issue:** Three sidecars share 2 vCPU / 4 GB RAM. Caveat #8 mentions this but dismisses it with "FerretDB is lightweight (~100 MB)." Under concurrent load (e.g., 5 users chatting simultaneously, 2 uploading documents for RAG), LibreChat (Node.js) can consume significant CPU for SSE streaming. The RAG API (Python FastAPI) also uses CPU for embeddings processing.

**Recommendation:**

- Raise the default task size to **4096 CPU / 8192 MB** or document when to upsize
- Add a sizing guide:
  | Concurrent Users | CPU | Memory | Est. Cost |
  |---|---|---|---|
  | 1–5 | 2048 | 4096 | ~$60-80 |
  | 5–20 | 4096 | 8192 | ~$120-160 |
  | 20+ | 8192 | 16384 | ~$240-320 |
- Consider splitting LibreChat and RAG API into separate task definitions if RAG is heavily used, allowing independent scaling

**Rationale:** The current 2 vCPU limit will likely be the first bottleneck in production. Better to be transparent about scaling limits upfront.

---

## Minor Issues & Refinements

### 13. Bedrock region is hardcoded to `us-east-1`

**Issue:** The VPC endpoint, IAM resources, and env vars all hardcode `us-east-1`. This limits deployment to a single region and will silently fail if someone deploys to `us-west-2`.

**Recommendation:** Derive region from the CDK environment (`Stack.of(self).region`) rather than hardcoding. The Bedrock VPC endpoint service name can be constructed dynamically.

---

### 14. S3 bucket naming will collide across accounts

**Issue:** Buckets named `uploads` and `logs` are very common names. S3 requires globally unique names. A second deployment or CI/CD environment will fail.

**Recommendation:** Use CDK's automatic naming (`s3.Bucket()` without `bucket_name`) or append a stack-specific prefix/suffix (e.g., `librechat-{environment}-uploads-{account-id}`).

---

### 15. No mention of CDK version requirement

**Issue:** The plan uses CDK v2 constructs but doesn't specify a minimum CDK version. Some features used (e.g., `ApplicationLoadBalancedFargateService`, `AwsCustomResource`) have minimum version requirements.

**Recommendation:** Pin to `aws-cdk-lib>=2.150.0` in `requirements.txt` and note the tested version.

---

### 16. ALB stickiness and WebSocket support not addressed

**Issue:** If LibreChat uses SSE or WebSockets for streaming, the ALB needs appropriate configuration. The 300s idle timeout helps, but session affinity and connection draining also matter.

**Recommendation:** Verify the target group attributes:

- Set `stickiness` to `lb_cookie` with 1-day duration (for session affinity)
- Confirm WebSocket support (ALB supports it natively; the 300s idle timeout is good)
- Add a note: `deregistration_delay.timeout_seconds` should be at least 300s so in-flight streams aren't cut during rolling deploys

---

### 17. Missing resource tags

**Issue:** No AWS tagging strategy is defined. Without tags, cost allocation, environment identification, and operational triage become harder.

**Recommendation:** Apply standard tags to all resources:

```python
Tags.of(self).add("Project", "LibreChat")
Tags.of(self).add("Environment", "production")  # make configurable
Tags.of(self).add("ManagedBy", "CDK")
```

---

### 18. The pgvector Lambda may need a VPC and VPC permissions

**Issue:** The Lambda Custom Resource for `CREATE EXTENSION vector` needs to connect to Aurora, which is in isolated subnets. The Lambda will need VPC attachment and appropriate security group rules.

**Recommendation:** Specify in the DatabaseStack section:

- Attach the Lambda to the VPC (in isolated subnets or via a VPC endpoint)
- Add a security group rule allowing 5432 from the Lambda SG
- Attach `AWSLambdaVPCAccessExecutionRole` managed policy
- Consider using `AwsCustomResource` with `install_latest_aws_sdk` for simplicity

---

### 19. No graceful shutdown / connection draining for ECS tasks

**Issue:** When ECS replaces a task (rolling deploy, scale-in, spot interruption), the three sidecars are killed simultaneously. FerretDB or RAG API may have in-flight queries to Aurora. LibreChat may have active SSE streams.

**Recommendation:**

- Add `stop_timeout` to the task definition (e.g., 60s)
- Document that LibreChat should handle SIGTERM gracefully (close SSE connections, flush pending DB writes)
- For FerretDB, a `stop_timeout` of 30s should suffice for in-flight PG queries

---

## Questions for Clarification

1. **Is this a single-region, single-account deployment, or do you plan to add DR (multi-region Aurora)?** The architecture doesn't address disaster recovery.

2. **How will secrets be rotated?** The plan creates secrets but doesn't mention rotation (e.g., `aws secretsmanager rotate-secret`). For a production service, database passwords should rotate regularly.

3. **What is the expected concurrent user count?** The cost estimate covers "low" and "medium" usage, but the architecture choices bound the capacity. Clarifying the target user count helps validate the sizing.

4. **Is the MeiliSearch + RabbitMQ stack (mentioned in caveat #2) needed for your use case?** If "Audio and search use MeiliSearch + RabbitMQ" and these features are needed, they will require additional infrastructure. Are these out of scope for this deployment?

5. **How will LibreChat container images be built/patched?** If LibreChat publishes `:latest` frequently, will the team rebuild a custom image (with the entrypoint baked in), or rely on runtime entrypoint generation? This affects the deployment strategy.

---

## Summary of Proposed Improvements

| # | Severity | Area | Issue |
|---|---|---|---|
| 1 | **Critical** | Missing Service | Redis required for streaming/scale but not deployed |
| 2 | **Critical** | Security | No TLS on FerretDB → Aurora connection |
| 3 | **Critical** | Reliability | `:latest` tags = non-reproducible deployments |
| 4 | **Critical** | Reliability | No container startup ordering / readiness checks |
| 5 | Important | Architecture | Cross-stack references not specified |
| 6 | Important | Config | Missing settings schema/environment customization |
| 7 | Important | Resilience | No Aurora backup retention or deletion protection |
| 8 | Important | Security | RAG API credentials and schema setup underspecified |
| 9 | Important | Operations | No CloudWatch alarms for cost or failure detection |
| 10 | Important | Implementation | Custom entrypoint script details missing |
| 11 | Important | Process | No CI/CD strategy for ongoing updates |
| 12 | Important | Performance | Resource contention at 2 vCPU understated |
| 13 | Minor | Portability | Bedrock region hardcoded |
| 14 | Minor | Operations | S3 bucket names will collide across accounts |
| 15 | Minor | Compatibility | CDK version not specified |
| 16 | Minor | Streaming | ALB stickiness/WebSocket details not documented |
| 17 | Minor | Cost/Tagging | No resource tags |
| 18 | Minor | Implementation | pgvector Lambda VPC/permissions underspecified |
| 19 | Minor | Operations | No graceful shutdown / connection draining |
| 20 | Minor | Implementation | `librechat` database referenced in connection URL but never explicitly created |
| 21 | Minor | Clarity | Architecture diagram ambiguous about RAG API → Aurora connection path |

---

## Second-Pass Review (2026-07-01)

The following items were identified during a follow-up review after the plan author resolved all 19 original issues. These are minor clarifications, not regressions.

### 20. `librechat` database referenced but not created

**Issue:** The FerretDB connection URL in PLAN.md uses `postgres://.../librechat` as the database path, and the `MONGO_URI` references `mongodb://localhost:27017/librechat`. However, the schema setup section only defines users and grants — it never creates the `librechat` PostgreSQL database. If only the default `postgres` database exists on the Aurora cluster, FerretDB will fail to connect at container startup.

**Resolution in PLAN.md:** Added `CREATE DATABASE librechat` (owned by Aurora master user) as step 1 of the schema setup Lambda/init-container, and renamed the section to "Database and schema setup" for clarity.

---

### 21. Architecture diagram ambiguous about RAG API → Aurora connection path

**Issue:** The "Inside ECS Task" diagram shows RAG API's arrow merging into the same vertical line as FerretDB's PostgreSQL connection. A implementer could misinterpret this as RAG API routing through FerretDB, when in fact both connect independently to Aurora PostgreSQL (FerretDB via MongoDB wire protocol translation, RAG API via direct psycopg2/asyncpg on port 5432).

**Resolution in PLAN.md:** Added a clarifying sentence beneath the diagram: *"RAG API connects directly to Aurora PostgreSQL (port 5432) — not through FerretDB."*

---

## Third-Pass Review (2026-07-01)

The following items were identified during a follow-up review after items 20–21 were verified as resolved. These are refinements and clarifications, not regressions.

---

### 22. RDS CA certificate bundle implementation underspecified

**Issue:** The plan correctly requires TLS on the FerretDB → Aurora connection and sets `sslmode=require` and `rds.force_ssl=1`, but the implementation of how the RDS CA certificate reaches the FerretDB container was vague — only saying *"bundle via custom entrypoint or use the system CA trust store."* The FerretDB image (Go binary on Alpine) may not include the RDS CA in its default cert pool, so FerretDB will fail to connect at startup when TLS is enforced.

**Resolution in PLAN.md:** The entrypoint section now specifies:
- Download the regional RDS CA bundle from `https://truststore.pki.rds.amazonaws.com/{region}/{region}-bundle.pem`
- Set `PGSSLROOTCERT=/etc/ssl/certs/rds-ca.pem`
- Install `ca-certificates` package in Alpine if the system trust store path is used instead

---

### 23. Secrets origin ambiguous — CDK-created vs. manual

**Issue:** The secrets table listed 7 secrets under the DatabaseStack section, but the deployment steps only created 3 of them manually. It was unclear whether JWT_SECRET, JWT_REFRESH_SECRET, and CREDS_KEY were created by CDK or needed manual creation as well.

**Resolution in PLAN.md:** The secrets table is now split into two groups with explicit headers:
- **Created by CDK (DatabaseStack):** Aurora credentials (auto by RDS), JWT_SECRET, JWT_REFRESH_SECRET, CREDS_KEY (via `secretsmanager.Secret`)
- **Must be created manually before deployment:** ferretdb credentials, rag credentials, nrp key

---

### 24. Route53 DNS left as a manual post-deploy step despite settings already collecting DOMAIN_NAME and HOSTED_ZONE_ID

**Issue:** The settings schema required `DOMAIN_NAME` and `HOSTED_ZONE_ID`, and the deployment flow referenced them, but the Route53 A record (aliasing to the ALB) was listed as a manual post-deploy step (#8). This meant DNS configuration was outside the IaC boundary, no audit trail, and a manual step required for every greenfield deployment.

**Resolution in PLAN.md:** Added a `### Route53` section to the ApplicationStack:
- `route53.ARecord` alias pointing to the ALB, using the imported hosted zone
- ACM certificate creation via `acm.Certificate` with DNS validation if `CERTIFICATE_ARN` is not provided
- Deployment step #8 updated to: *"DNS is configured automatically by ApplicationStack (Route53 A record alias → ALB). No manual step needed."*

---

### 25. Database setup mechanism ambiguous — two approaches given without recommendation

**Issue:** The schema setup section offered two approaches (Lambda Custom Resource or init container) without guidance. An implementer new to CDK may choose the less suitable path (init container), which lacks CDK lifecycle integration and makes secrets access harder.

**Resolution in PLAN.md:** The parenthetical now reads *"(Lambda Custom Resource — consistent with the pgvector extension setup, recommended)"* with a clear recommendation. Rationale: consistency with the existing Lambda for `CREATE EXTENSION vector`, easier access to CDK-managed secrets, and full CloudFormation lifecycle management.

---

### 26. CDK project layout missing `config/` directory

**Issue:** The project layout tree diagram did not include `librechat_cdk/config/settings.py`, which is referenced in deployment step #3. Running `cdk synth` before creating this file would fail with an import error.

**Resolution in PLAN.md:** Added `├── config/` followed by `│   └── settings.py` to the project layout tree under `librechat_cdk/`.
