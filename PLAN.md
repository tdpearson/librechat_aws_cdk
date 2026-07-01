# LibreChat AWS CDK Deployment Plan

## Architecture Overview

```
User → Route53 → ACM → WAF → ALB (SSL) → ECS Fargate (LibreChat + FerretDB + RAG + Redis)
                                                              ↓
                                                    Aurora PG/pgvector
                                                        (port 5432)
                                                              ↓
                                                          S3 (uploads)
```

```
Inside ECS Task:
┌────────────────────────────────────────────────────┐
│  LibreChat ──MongoDB wire──▶FerretDB               │
│  :3080               :27017                        │
│                           ┃                        │
│  RAG API ────PostgreSQL──┘                          │
│  :8000                                               │
│                                                     │
│  Redis  ◀─── SSE backplane ──▶ LibreChat            │
│  :6379                                               │
└───────────────────────┼────────────────────────────┘
                        │
                        ▼
               Aurora PG + pgvector
          ┌──────────────────────┐
          │ documentdb_data     │ ← FerretDB data
          ├──────────────────────┤
          │ public schema       │ ← RAG API data
          └──────────────────────┘
```

### Authentication Flow

```
User → Route53 → ALB (SSL) → LibreChat (OIDC client)
                                    |
                            unauthorized → redirect to IdP
                                    |
                                    v
                          Cognito User Pool
                           (SAML SP proxy)
                                    |
                            SAML redirect
                                    |
                                    v
                          CILogin / Ping
                            (SAML IdP)
```

After successful SAML auth, Cognito issues OIDC tokens to LibreChat, which validates the ID token and creates a local session. WAF rate-limiting and IP reputation rules still apply for authenticated traffic.

### AWS Services

All AWS services: ECS Fargate, S3, Aurora Serverless PostgreSQL + pgvector, ALB, WAF, **Cognito User Pool**.
FerretDB runs as a sidecar translating MongoDB wire protocol to PostgreSQL queries — replaces DocumentDB entirely.
RAG API connects directly to Aurora PostgreSQL (port 5432) — not through FerretDB.

Throttling handled by WAF rate-based rules (no API Gateway). Single NAT Gateway for cost savings.

---

## Stack Organization (4 stacks)

| Stack | Resources |
|---|---|
| **NetworkStack** | VPC (3 AZs), subnets, 1 NAT Gateway, VPC Endpoints, S3 buckets |
| **DatabaseStack** | Aurora Serverless v2 PostgreSQL + pgvector, Secrets |
| **AuthStack** | Cognito User Pool, App Client, SAML IdP, Pre Token Gen Lambda, Groups |
| **ApplicationStack** | ECS Cluster, Fargate Task Def (LibreChat + FerretDB + Redis + RAG API), ALB, WAF |

Dependency: `NetworkStack → DatabaseStack → ApplicationStack ← AuthStack`

AuthStack has no infrastructure dependencies (no VPC or database) so it can be deployed alongside NetworkStack or DatabaseStack.

### Cross-Stack Communication

Values flow between stacks using **SSM Parameter Store** (preferred over CloudFormation exports, which have a 200-export-per-stack limit):

| From → To | Value | Mechanism |
|---|---|---|
| NetworkStack → DatabaseStack | VPC ID, isolated subnet IDs, SG IDs | `ec2.Vpc.fromLookup()` or `ssm.StringParameter` writes + `ssm.StringParameter.valueFromLookup()` |
| NetworkStack → ApplicationStack | S3 bucket names, VPC, subnet IDs, SG IDs | `ssm.StringParameter` + `s3.Bucket.fromBucketName()` |
| DatabaseStack → ApplicationStack | Aurora cluster endpoint, port, security group | `ssm.StringParameter` with connection strings constructed via `Fn.join` |
| AuthStack → ApplicationStack | Cognito User Pool ID, App Client ID, OIDC Issuer URL, Client Secret ARN | `ssm.StringParameter` + Secrets Manager secret ARN |

- **Aurora endpoint resolution**: `cluster.clusterEndpoint.hostname` + `cluster.clusterEndpoint.port` stored as SSM parameters
- **FerretDB connection string** constructed in ApplicationStack via `Fn.join` and `Ref` to the cluster endpoint attribute:
  `postgres://<ferretdb_user>:<ferretdb_pass>@<aurora_endpoint>:5432/librechat?sslmode=require`
- **RAG API connection string** constructed similarly, using the `/librechat/rag/credentials` secret and the same Aurora endpoint
- **S3 bucket references**: Imported via `s3.Bucket.fromBucketName(this, "UploadsBucket", <ssm-parameter-value>)`
- **Security groups**: Imported via `ec2.SecurityGroup.fromSecurityGroupId()`

> ⚠️ Use SSM Parameter Store (`aws_ssm.StringParameter`) instead of CloudFormation exports (`cfnOutput`) for cross-stack values. SSM has a 10,000 parameter limit vs CloudFormation's 200 export limit per stack. This is especially important as the deployment grows (e.g., adding MeiliSearch, RabbitMQ, or monitoring stacks). For sensitive values (passwords, secrets), continue using Secrets Manager.

---

## NetworkStack

- **VPC**: `10.0.0.0/16`, 3 AZs
- **Subnets**:
  - Public (`/24` per AZ): ALB
  - Private w/ egress (`/24` per AZ): ECS Fargate
  - Isolated (`/24` per AZ): Aurora PostgreSQL
- **NAT Gateway**: 1 (single-AZ, cost savings)
- **VPC Endpoints**:
  - S3 Gateway Endpoint (free)
  - Interface Endpoints: ECR API, ECR DKR, Secrets Manager, CloudWatch Logs, Bedrock Runtime (`com.amazonaws.{region}.bedrock-runtime` — derive from `Stack.of(self).region`, Private DNS enabled)
- **S3**:
  - `librechat-{env}-{account}-uploads` bucket (auto-named via `s3.Bucket()` without `bucket_name`, or with an account/env prefix to ensure global uniqueness): Block public access, **SSE-S3 encryption** (`encryption=s3.BucketEncryption.S3_MANAGED`), **versioning enabled** (`versioned=True`), presigned URL strategy, CORS for LibreChat domain, lifecycle: Glacier @ 90d → delete @ 365d (plus version expiration @ 365d for old versions)
  - `librechat-{env}-{account}-logs` bucket: ALB access logs, SSE-S3 encryption, lifecycle: delete @ 365d

Constructs: `ec2.Vpc`, `ec2.GatewayVpcEndpoint`, `ec2.InterfaceVpcEndpoint`, `s3.Bucket`

---

## DatabaseStack

### Aurora Serverless PostgreSQL + pgvector
- `rds.DatabaseCluster` with Serverless v2
- Engine: Aurora PostgreSQL 15.5+
- Scaling: 2.0–8 ACU, auto-pause disabled (1 ACU = ~2 GiB RAM; combined FerretDB + RAG workloads need the headroom)
- **Backup retention**: 35 days, preferred window `03:00-04:00 UTC`
- **Maintenance window**: `sun:05:00-sun:06:00 UTC` (must not overlap with backup window above; this avoids backup/maintenance contention)
- **Deletion protection**: enabled (prevents accidental `cdk destroy`)
- **Performance Insights**: enabled
- pgvector extension enabled via a **dedicated Lambda function** (NOT `AwsCustomResource` — it does not support VPC placement)
  - Use `python_lambda.PythonFunction` (or `nodejs_lambda.NodejsFunction`) with:
    - VPC attachment in isolated subnets
    - `psycopg2` bundled in a Lambda layer
    - Security group rule allowing port 5432 from Lambda SG to Aurora SG
    - IAM: `AWSLambdaVPCAccessExecutionRole` managed policy attached
  - Backed by a `CustomResource` in the DatabaseStack that runs `CREATE EXTENSION vector;`
- Data API enabled
- Private isolated subnets, SG allows 5432 from ECS SG
- Parameter group: `rds.force_ssl=1` (enforce TLS on all connections)
- **Safe teardown**: To destroy the stack, first disable deletion protection, then take a manual final snapshot.

### Secrets Manager

**Created by CDK (DatabaseStack):**
| Secret | Contents |
|---|---|
| `/librechat/aurora/credentials` | Aurora master user/password (auto-created by `rds.DatabaseCluster`) |
| `/librechat/jwt/secret` | JWT_SECRET (generated by `secretsmanager.Secret` with auto-generated password) |
| `/librechat/jwt/refresh` | JWT_REFRESH_SECRET |
| `/librechat/creds/key` | CREDS_KEY |

**Must be created manually before deployment (step #6 in Deployment Steps):**
> ⚠️ **Deployment ordering trap**: If you run `cdk deploy --all` before creating these secrets, ApplicationStack will fail with an opaque "secret not found" error. Create these secrets in step #6 **before** deploying ApplicationStack. Consider adding a pre-deployment validation script (`scripts/validate_secrets.py`) that checks for existence of all required secrets and fails with a clear message before CloudFormation execution.
| Secret | Contents |
|---|---|
| `/librechat/ferretdb/credentials` | FerretDB PG user (limited to `documentdb_data` schema) |
| `/librechat/rag/credentials` | RAG API PG user (limited to `public` schema, `SELECT/INSERT/UPDATE/DELETE` on vector tables) |
| `/librechat/nrp/key` | NRP bearer token (generated at NRP portal) |

**Database and schema setup** (Lambda Custom Resource — consistent with the pgvector extension setup, recommended):
1. Create the `librechat` database (owned by the Aurora master user) — referenced in FerretDB connection URL (`/librechat`)
2. Create dedicated `rag` user with password from `/librechat/rag/credentials`
3. Grant `USAGE` on `public` schema, `SELECT/INSERT/UPDATE/DELETE` on all vector tables
4. Document that RAG API creates its own pgvector tables at startup if they don't exist
5. The FerretDB user and RAG API user are distinct — least-privilege separation prevents cross-component data access

---

## AuthStack

### Cognito User Pool
- `cognito.UserPool` with `self_sign_up_enabled=False`, email-only sign-in aliases
- Password policy: 12 char minimum, digits + symbols + uppercase + lowercase
- `removal_policy=RemovalPolicy.RETAIN` — users/groups survive `cdk destroy`
- Account recovery: email only

### Cognito App Client (OIDC for LibreChat)
- OAuth 2.0 authorization code grant with PKCE
- Scopes: `openid`, `profile`, `email`
- Callback URLs: `https://{DOMAIN_NAME}/oauth/openid/callback`, `https://{DOMAIN_NAME}/api/admin/oauth/openid/callback`
- Logout URL: `https://{DOMAIN_NAME}/login`
- `generate_secret=True` — client secret created by Cognito, stored in Secrets Manager
- `supported_identity_providers`: SAML provider only (CILogin or Ping) — no Cognito-native user store exposed

### SAML Identity Provider (CILogin / Ping)
- `UserPoolIdentityProviderSaml` pointed at CILogin or Ping
- Metadata: provided via `MetadataURL` for automatic certificate rotation, or static XML if URL is not available
- Attribute mapping:
  | Cognito Attribute | SAML Attribute (CILogin) | SAML Attribute (Ping) |
  |---|---|---|
  | `email` | `urn:oid:0.9.2342.19200300.100.1.3` | `mail` |
  | `given_name` | `urn:oid:2.5.4.42` | `givenName` |
  | `family_name` | `urn:oid:2.5.4.4` | `sn` |
  | `custom:saml_groups` | `memberOf` (confirm with IdP admin) | `memberOf` or `groups` |
- `idp_signout=True` if IdP supports SLO
- `request_signing_algorithm=RSA_SHA256`

### Cognito Domain
- `UserPoolDomain` with unique prefix (e.g., `librechat-{env}-{account}`)
- Hosts the managed login UI that bridges SAML → OIDC

### Pre Token Generation Lambda (SAML Group → Cognito Group Mapping)
- **Trigger**: `UserPoolOperation.PRE_TOKEN_GENERATION` with trigger event version `V2_0`
  - ⚠️ Use `UserPoolOperation.PRE_TOKEN_GENERATION` (not `PRE_TOKEN_GENERATION_CONFIG`). The `V2_0` version enables the `groupOverrideDetails` capability needed for group mapping in the ID token.
- **Runtime**: Node.js 20.x
- **Purpose**: Map SAML group attribute to `cognito:groups` claim in the OIDC ID token
- **Logic**:
  1. Read `custom:saml_groups` user attribute (populated from SAML assertion via attribute mapping)
  2. Parse group names from IdP format (DNs like `CN=name,OU=...,DC=...` or simple names)
  3. Map external group names to Cognito-internal group names via a configurable mapping
  4. Set `groupOverrideDetails.groupsToOverride` on the response so the `cognito:groups` claim appears in the ID token
- **IAM**: Basic Lambda execution role with CloudWatch Logs write
- **No VPC needed** — Lambda only processes the Cognito trigger event

### Cognito Groups (RBAC)
- Defined via `CfnUserPoolGroup`:
  - `librechat-users` — standard application access (role for `OPENID_REQUIRED_ROLE`)
  - `librechat-admins` — admin panel access (role for `OPENID_ADMIN_ROLE`)
- Groups are populated at runtime by the Pre Token Generation Lambda from SAML attributes, not manually assigned

### SAML SP Metadata (for IdP Registration)
- **ACS URL**: `https://{cognito-domain}.auth.{region}.amazoncognito.com/saml2/idpresponse`
- **Entity ID**: `urn:amazon:cognito:sp:{user-pool-id}`
- **SP metadata URL**: `https://{cognito-domain}.auth.{region}.amazoncognito.com/saml2/metadata/{pool-id}`
- These values are exported as CloudFormation outputs for manual registration in CILogin/Ping

### Cross-Stack Outputs (AuthStack → ApplicationStack)

| Export Name | Value |
|---|---|
| `librechat-user-pool-id` | User Pool ID |
| `librechat-app-client-id` | App Client ID |
| `librechat-openid-issuer` | `https://cognito-idp.{region}.amazonaws.com/{pool-id}` |
| `librechat-cognito-client-secret-arn` | Secrets Manager ARN for client secret |

---

## ApplicationStack

### ECS Fargate
- **Cluster**: `ecs.Cluster`, container insights enabled
- **Log retention**: All ECS container log groups (`librechat`, `ferretdb`, `redis`, `rag_api`) and Lambda log groups should set `log_retention=logs.RetentionDays.SIX_MONTHS` to prevent unbounded log cost growth. Similarly set retention on ALB access logs in S3 via lifecycle policy (Glacier @ 90d → delete @ 365d).
- **Task Definition**: `ecs.FargateTaskDefinition`, 4096 CPU / 8192 MB (see sizing guide below for adjustments)
  - `stop_timeout`: 60s (grace period for containers to drain connections on shutdown)
- LibreChat should handle SIGTERM: close active SSE streams and flush pending DB writes
- FerretDB `stop_timeout`: 30s (in-flight PG queries complete quickly)
- **Service**: `ecs_patterns.ApplicationLoadBalancedFargateService`
  - 2 tasks (min), auto-scale to 10 (CPU @ 70%, Memory @ 80%)
  - `assign_public_ip=False`
  - Health check: `GET /api/health` (or `/health`) port 3080 — use a deeper endpoint that verifies database and Redis connectivity instead of a simple `GET /` that may return 200 even when the app is in a broken state. Verify which health endpoint LibreChat exposes and configure accordingly.

### Containers (sidecar pattern in one task definition)

**1. LibreChat** (`ghcr.io/danny-avila/librechat:v1.2.3`)
- Port 3080
- Env vars: `HOST`, `PORT`, `NODE_ENV`, `RAG_API_URL=http://localhost:8000`, `ENDPOINTS=bedrock,custom`, `BEDROCK_AWS_DEFAULT_REGION={region}` — set from `Stack.of(self).region`, `REDIS_URI=redis://localhost:6379`
- Secrets: JWT_SECRET, JWT_REFRESH_SECRET, CREDS_KEY, NRP_API_KEY
- `MONGO_URI=mongodb://localhost:27017/librechat` — connects to FerretDB sidecar
- **OIDC env vars** (from AuthStack cross-stack exports):
  - `OPENID_CLIENT_ID` = Cognito app client ID
  - `OPENID_CLIENT_SECRET` = Cognito client secret (from Secrets Manager)
  - `OPENID_ISSUER` = `https://cognito-idp.{region}.amazonaws.com/{pool-id}`
  - `OPENID_SESSION_SECRET` = generated with `openssl rand -hex 32`, stored in Secrets Manager
  - ⚠️ **Rotation note**: If this secret is rotated, all active LibreChat sessions will be invalidated, forcing users to re-authenticate. Verify whether LibreChat supports multiple valid session secrets (some OIDC clients do). If not, plan for a maintenance window during rotation.
  - `OPENID_SCOPE=openid profile email`
  - `OPENID_CALLBACK_URL=/oauth/openid/callback`
  - `DOMAIN_SERVER=https://{DOMAIN_NAME}`
  - `DOMAIN_CLIENT=https://{DOMAIN_NAME}`
  - `OPENID_REQUIRED_ROLE=librechat-users`
  - `OPENID_REQUIRED_ROLE_PARAMETER_PATH=cognito:groups`
  - `OPENID_REQUIRED_ROLE_TOKEN_KIND=id`
  - `OPENID_ADMIN_ROLE=librechat-admins`
  - `OPENID_ADMIN_ROLE_PARAMETER_PATH=cognito:groups`
  - `OPENID_ADMIN_ROLE_TOKEN_KIND=id`
  - `OPENID_EMAIL_CLAIM=email`
  - `OPENID_USERNAME_CLAIM=sub`
  - `ALLOW_EMAIL_LOGIN=false`
  - `ALLOW_REGISTRATION=false`
  - `ALLOW_PASSWORD_RESET=false`
  - `ALLOW_SOCIAL_LOGIN=false`
- CloudWatch Logs stream: `librechat`
- Custom entrypoint generates `/app/librechat.yaml` at runtime. Skeleton:

  ```bash
  #!/bin/sh
  # Wait for FerretDB
  until nc -z localhost 27017; do sleep 1; done

  # Template librechat.yaml from env vars
  cat > /app/librechat.yaml <<EOF
  version: "1.0"
  fileStrategy: s3
  s3:
    bucket: \${S3_UPLOADS_BUCKET}
    region: \${AWS_REGION}
  endpoints:
    bedrock:
      models:
        default: ["claude-sonnet-4-5-20250929"]
      region: \${BEDROCK_AWS_DEFAULT_REGION}
    custom:
      - name: "nrp"
        apiKey: \${NRP_API_KEY}
        baseURL: "https://api.nrp.ai/v1"
        models:
          default: ["qwen3", "qwen3-small", "gpt-oss", "gemma"]
        dropParams: ["stop", "frequency_penalty", "presence_penalty"]
  EOF

  exec node /app/server.js
  ```

  Template variables (`\${VAR}`) are substituted by the shell at runtime. S3 bucket name and Bedrock region are injected via ECS environment variables, not baked into the image.

**2. FerretDB** (`ghcr.io/ferretdb/ferretdb:2.7.0`)
- Port 27017
- Env vars: `FERRETDB_POSTGRESQL_URL=postgres://<ferretdb_user>:<ferretdb_pass>@<aurora_endpoint>:5432/librechat?sslmode=require` (constructed from secrets)
- Aurora cluster must have `rds.force_ssl` parameter set to `1` (enforce TLS on all connections)
- The RDS CA certificate bundle must be available in the FerretDB container. **Preferred approach**: The Alpine-based image's system trust store (`/etc/ssl/certs/ca-certificates.crt`) already includes the Amazon RDS root CA for most regions — no action needed. **If the system trust store does not cover your region's CA**: Build a custom FerretDB image that bundles the regional bundle, or mount it via EFS. **Avoid** downloading the bundle at container startup (`wget https://truststore.pki.rds.amazonaws.com/...`) because ECS tasks in private subnets depend on NAT Gateway for outbound internet access — this adds startup latency and a single-AZ dependency.
- CloudWatch Logs stream: `ferretdb`
- Translates LibreChat's MongoDB wire protocol to PostgreSQL queries
- Stores data in `documentdb_data` schema of Aurora PG
- Minimal resource footprint (~100 MB RAM, Go binary)

**3. Redis** (`redis:7-alpine`)
- Port 6379
- No persistence or auth required (single-task in-memory pub/sub backplane)
- Command: `redis-server --save "" --appendonly no`
- CloudWatch Logs stream: `redis`
- Minimal resource footprint (~30 MB RAM)

**4. RAG API** (`registry.librechat.ai/danny-avila/librechat-rag-api-dev-lite@sha256:<DIGEST>` — no versioned tag published yet; pin to a known-good image digest. Check the registry periodically for versioned releases and update the pin. **Do not use `:latest`** — it can introduce breaking changes during task restarts.)
- Port 8000
- Env vars: `DB_HOST`, `DB_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `RAG_PORT`, `EMBEDDINGS_PROVIDER`, `EMBEDDINGS_MODEL`, `PGVECTOR_CREATE_EXTENSION=False` (extension pre-installed on Aurora)
- Secrets: POSTGRES_PASSWORD
- CloudWatch Logs stream: `rag_api`

### Container Startup Ordering

- **LibreChat depends on FerretDB**: `container.add_container_dependencies(...)` with `condition=ContainerDependencyCondition.HEALTHY`
- **FerretDB health check**: `pg_isready` against Aurora via the FerretDB container (or port check on 27017)
- **LibreChat entrypoint**: Retry loop that waits for FerretDB on `localhost:27017` before starting the Node.js process
- **RAG API entrypoint**: Startup retry with exponential backoff for the Aurora connection (max 30s)
- **Redis**: No dependencies; starts first and is available immediately

### IAM
- **Task Role**:
  - S3 read/write on uploads bucket
  - Secrets Manager read on specific secrets
  - Bedrock: `bedrock:InvokeModel`, `bedrock:InvokeModelWithResponseStream`
    - Resource: `arn:aws:bedrock:{region}::foundation-model/anthropic.claude-sonnet-4-5-20250929-v1:0` — constructed from `Stack.of(self).region`
    - (Expand resource list when adding more models)
- **Execution Role**: ECR pull, CloudWatch Logs write

### ALB
- Created by `ApplicationLoadBalancedFargateService`
- ACM certificate, HTTP→HTTPS redirect
- Idle timeout: 300s (for streaming AI responses)
- Access logs to S3 logs bucket
- **Target group attributes**:
  - `stickiness`: `lb_cookie` with 1-day duration (session affinity for SSE streaming)
  - `deregistration_delay.timeout_seconds`: 300s (prevent cutting in-flight streams during rolling deploys)
- ALB natively supports WebSockets; the 300s idle timeout covers both SSE and WebSocket connections

### WAF
- `wafv2.CfnWebACL`, scope `REGIONAL`, associated with ALB
- Rules (in order):
  1. AWS Managed Core Rule Set (priority 0)
  2. Known Bad Inputs / SQLi / XSS (priority 10)
  3. IP Reputation List (priority 20)
  4. Rate-based: 2000 requests per 5-min per IP (priority 40, block action)

### Route53

- **A record** created in ApplicationStack: `route53.ARecord` alias targeting the ALB DNS name
- Zone imported via `route53.HostedZone.from_hosted_zone_attributes()` using `HOSTED_ZONE_ID` and `DOMAIN_NAME` from settings
- **ACM certificate** (if `CERTIFICATE_ARN` not provided): `acm.Certificate` with DNS validation via the Route53 zone, created in ApplicationStack before the ALB
- This eliminates the manual DNS step — DNS is configured automatically during `cdk deploy`

### Resource Tagging

Apply standard tags to all resources across every stack in `app.py`:

```python
Tags.of(app).add("Project", "LibreChat")
Tags.of(app).add("Environment", "<environment>")  # from settings
Tags.of(app).add("ManagedBy", "CDK")
```

This enables cost allocation by environment and operational triage.

### Security Validation (cdk-nag)

Add `cdk-nag` security checks to `app.py` to catch IAM, S3, and network misconfigurations during `cdk synth`:

```python
from aws_cdk import Aspects
from cdk_nag import AwsSolutionsChecks
Aspects.of(app).add(AwsSolutionsChecks())
```

Add `cdk-nag>=2.0.0` to `requirements.txt`. Run `cdk synth` and verify no `NagMessage` errors before deploying. Common items that will be flagged:
- S3 buckets without `enforce_ssl`
- Aurora clusters without explicit `storage_encrypted`
- IAM policies with broad resource targets (narrow to specific ARNs)

### Task Sizing Guide

Default: **4096 CPU / 8192 MB** — suitable for 5–20 concurrent users. Adjust based on load:

| Concurrent Users | CPU (vCPU) | Memory (MB) | Est. Monthly Fargate Cost |
|---|---|---|---|
| 1–5 | 2048 | 4096 | ~$60–80 |
| 5–20 | 4096 | 8192 | ~$120–160 |
| 20+ | 8192 | 16384 | ~$240–320 |

For heavy RAG usage, consider splitting LibreChat and RAG API into separate task definitions to allow independent scaling.

---

## Monitoring & Alarms

Container Insights enabled on ECS Cluster. The following CloudWatch alarms are recommended:

Additionally, create a **CloudWatch Dashboard** (`cloudwatch.Dashboard`) in the ApplicationStack (or a separate MonitoringStack) with widgets for:
- ECS CPU / Memory utilization per service
- Aurora ACU utilization and connections
- ALB request count, latency (p50/p95/p99), and 5xx count
- WAF BlockedRequests rate
- ECS task count (desired vs running vs max)
- Log Insights query results for common error patterns

This dashboard provides a single-pane-of-glass view for operational triage.

| Alarm | Metric | Threshold | Action |
|---|---|---|---|
| ECS CPU High | `ECS/Service CPUUtilization` | >80% for 5 min | SNS → Email |
| Aurora ACU High | `RDS/ServerlessDatabaseCapacity` | >6 ACU for 10 min | SNS → Email (cost signal) |
| ALB 5xx Spike | `AWS/ApplicationELB/HTTPCode_Target_5XX_Count` | >10 in 5 min | SNS → Email |
| WAF Blocked Spike | `AWS/WAFV2/BlockedRequests` | >100 in 5 min | SNS → Email (possible attack) |
| Task Count Maxed | ECS desired vs running count | desired == running == max | Investigate capacity ceiling |

Alarms can be added to the ApplicationStack or as a separate `MonitoringStack` using `aws-cdk-lib/aws-cloudwatch` and `aws-cdk-lib/aws-sns`.

---

## CDK Project Layout

```
librechat-cdk/
├── app.py
├── cdk.json
├── requirements.txt  # aws-cdk-lib>=2.150.0
├── librechat_cdk/
│   ├── __init__.py
│   ├── config/
│   │   └── settings.py
│   ├── stacks/
│   │   ├── __init__.py
│   │   ├── network_stack.py
│   │   ├── database_stack.py
│   │   ├── auth_stack.py
│   │   └── application_stack.py
│   └── lambda/
│       ├── pgvector_setup/
│       │   ├── index.py
│       │   └── requirements.txt
│       └── saml_group_mapping/
│           ├── index.js
│           └── group_mapping.json   # configurable IdP group → Cognito group mapping
└── tests/
    ├── __init__.py
    ├── test_network_stack.py     # CDK snapshot + assertions
    ├── test_database_stack.py
    ├── test_auth_stack.py
    └── test_application_stack.py
```

**Testing**: Use `pytest` with `aws-cdk-lib/assertions` for CDK snapshot tests and fine-grained assertions (e.g., "SG allows 5432 from ECS only", "S3 bucket has encryption enabled"). Add to `requirements.txt`:
```
pytest>=8.0
aws-cdk-lib>=2.150.0
```
Run tests: `python -m pytest tests/ -v`

---

## Deployment Steps

```bash
# 1. Bootstrap CDK (one-time, per region)
#    If stacks deploy resources in multiple regions, bootstrap each one:
cdk bootstrap aws://ACCOUNT-NUMBER/us-east-1
cdk bootstrap aws://ACCOUNT-NUMBER/us-west-2   # if needed for Bedrock or cross-region resources

# 2. Install dependencies
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. Configure settings
#    Three options (choose one):
#
#    Option A — `cdk.json` context (recommended):
#      Add a `"context"` section to cdk.json with environment-specific overrides.
#      Use `cdk deploy --context KEY=VALUE` for per-deploy overrides.
#      The settings module reads from `node.try_get_context("KEY")`.
#      This is the most CDK-idiomatic approach.
#
#    Option B — Environment variables:
#      The settings module reads from `os.environ.get("KEY")`.
#      Simple, but requires shell env setup before each deploy.
#
#    Option C — `librechat_cdk/config/settings.py` class:
#      Hard-coded defaults in Python. Least flexible for multi-env.
#
#    Schema (valid for all options):
#
#    # Required
#    DOMAIN_NAME: str         # e.g., "chat.example.com"
#    HOSTED_ZONE_ID: str      # Route53 zone ID
#    CERTIFICATE_ARN: str     # ACM certificate ARN (or create in stack)
#
#    # Optional with defaults
#    VPC_CIDR: str = "10.0.0.0/16"
#    AURORA_MIN_ACU: int = 2
#    AURORA_MAX_ACU: int = 8
#    ECS_CPU: int = 4096
#    ECS_MEMORY: int = 8192
#    ECS_MIN_TASKS: int = 2
#    ECS_MAX_TASKS: int = 10
#    BEDROCK_REGION: str = "us-east-1"
#    ENVIRONMENT: str = "production"
#
#    # Auth (Cognito / SAML) — optional with defaults
#    COGNITO_DOMAIN_PREFIX: str = "librechat"          # Unique Cognito domain prefix (global uniqueness)
#    SAML_IDP_METADATA_URL: str = ""                   # CILogin/Ping metadata URL (e.g., https://idp.example.com/saml2/metadata)
#    SAML_IDP_NAME: str = "CILogin"                    # Display name, e.g., "CILogin" or "Ping"
#    SAML_IDP_GROUP_ATTRIBUTE: str = "memberOf"        # SAML assertion attribute for groups
#    SAML_IDP_EMAIL_ATTRIBUTE: str = ""                # Override default email OID if needed
#    SAML_GROUP_MAPPING: dict = {
#        "librechat-users": "librechat-users",
#        "librechat-admins": "librechat-admins",
#    }
#    SAML_IDP_SIGNOUT: bool = True                     # Enable SAML Single Logout
#    SAML_ENCRYPTED_RESPONSES: bool = False            # Set True if IdP requires encrypted assertions

# 4. Request Bedrock model access
#    (AWS Console → Bedrock → Model access → Request Claude Sonnet 4.5)

# 5. Generate NRP API token at https://nrp.ai portal → LLM Token page

# 6. Create external secrets
aws secretsmanager create-secret --name /librechat/ferretdb/credentials \
    --secret-string '{"username":"ferretdb","password":"<generate-this>"}'
aws secretsmanager create-secret --name /librechat/rag/credentials \
    --secret-string '{"username":"rag_api","password":"<generate-this>"}'
aws secretsmanager create-secret --name /librechat/nrp/key \
    --secret-string "<nrp-bearer-token>"
aws secretsmanager create-secret --name /librechat/openid/session-secret \
    --secret-string "$(openssl rand -hex 32)"

# 7. Deploy stacks in order
cdk deploy LibreChatNetwork
cdk deploy LibreChatDatabase     # ~25-30 min (Aurora)
cdk deploy LibreChatAuth         # No infra deps, can deploy in parallel with Database

# 8. Register Cognito SAML SP with CILogin/Ping (one-time, manual)
#    a) Retrieve Cognito SAML metadata URL from AuthStack outputs:
#       https://{cognito-domain}.auth.{region}.amazoncognito.com/saml2/metadata/{pool-id}
#    b) Register as a new SAML application in CILogin or Ping using:
#       - ACS URL: https://{cognito-domain}.auth.{region}.amazoncognito.com/saml2/idpresponse
#       - Entity ID: urn:amazon:cognito:sp:{user-pool-id}
#       - NameID format: emailAddress
#       - Attribute mapping: email, givenName, surname, groups (confirm OIDs with IdP admin)
#    c) Confirm the IdP can reach the ACS URL (no VPC/network restrictions)

# 9. Deploy ApplicationStack (requires AuthStack + SAML registration + DatabaseStack complete)
cdk deploy LibreChatApplication

# 10. DNS is configured automatically by ApplicationStack (Route53 A record alias → ALB). No manual step needed.
```

## CI/CD Strategy

**Minimum**: Use `cdk deploy LibreChatApplication --hotswap` for fast container-only updates (skips CloudFormation for unchanged infra).

**Recommended**: Add a GitHub Actions workflow:

```yaml
# .github/workflows/deploy.yml
on:
  push:
    branches: [main]
jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install -r requirements.txt
      - run: cdk synth
      - run: cdk deploy --all --require-approval any-change
```

For more advanced deployments, reference the [`cdk-pipelines`](https://docs.aws.amazon.com/cdk/v2/guide/cdk_pipeline.html) module to create a self-mutating deployment pipeline with approval gates.

**Image updates**: When updating container image tags, update the pin in `application_stack.py` and run `cdk deploy LibreChatApplication` — this triggers a rolling ECS update with zero downtime (thanks to 300s deregistration delay).

## Post-Deploy Manual Steps
1. Add AI provider keys via Secrets Manager if not done (NRP key)
2. **Verify SSO flow**: navigate to `https://{DOMAIN_NAME}` → should redirect to Cognito → redirect to CILogin/Ping login → after auth, land in LibreChat with a valid session
   - ⚠️ **First-time auto-provisioning**: Test with a brand-new SAML user who has never logged in before. If `ALLOW_REGISTRATION=false` blocks the first OIDC federated user from being created, set up a separate test with a user from each group (`librechat-users`, `librechat-admins`). The first login will reveal whether auto-provisioning works with `ALLOW_REGISTRATION=false`.
3. **Verify RBAC filtering**: a user NOT in the `librechat-users` SAML group should receive a 401 or access denied after IdP login
4. **Verify admin access**: a user in the `librechat-admins` SAML group should see the admin panel in LibreChat
5. Check **Pre Token Generation Lambda** logs in CloudWatch to confirm group attribute parsing is correct (the first login will reveal the exact SAML attribute format)
6. Verify Bedrock connection: start a chat using Sonnet 4.5 — confirm streaming works
7. Verify NRP connection: start a chat using qwen3 or gpt-oss
8. If Bedrock streaming fails, check for `temperature`/`top_p` conflict in LibreChat's Bedrock config (Sonnet 4.5 only accepts one)
9. Verify S3 file uploads work
10. Test RAG by uploading a document and querying

---

## Key Caveats

1. **FerretDB compatibility**: LibreChat team has validated all 29 Mongoose models and 98 custom indexes against FerretDB v2.7.0 (still the latest release). TTL indexes, sparse unique indexes, partialFilterExpression, `$lookup`, and Mongoose `populate()` all work. Production retry utilities exist for deadlock recovery. The LibreChat team actively maintains FerretDB compatibility with dedicated integration tests (`packages/data-schemas/misc/ferretdb/`). Recent PRs (#11769, #12736) have specifically fixed FerretDB/CosmosDB compatibility issues as they arise.
2. **✅ Change streams not used**: FerretDB does not implement MongoDB change streams, but LibreChat does not use them. Real-time AI response streaming uses SSE + Redis pub/sub (see `packages/api/src/stream/`). Audio and search use MeiliSearch + RabbitMQ. LibreChat's database access is standard CRUD (find, insert, update, delete, cursor pagination) — all fully supported by FerretDB. The LibreChat team actively maintains FerretDB compatibility with dedicated test suites (`packages/data-schemas/misc/ferretdb/*.spec.ts`).
3. **pgvector**: Requires Lambda Custom Resource to run `CREATE EXTENSION vector;` — cannot be done via CloudFormation alone. Set `PGVECTOR_CREATE_EXTENSION=False` on the RAG API container (extension pre-installed on Aurora).
4. **FerretDB translation overhead**: MongoDB wire protocol → PostgreSQL SQL adds sub-millisecond latency per query. LibreChat connects to FerretDB on localhost:27017 within the same task — no network hop.
5. **LibreChat config files**: `librechat.yaml` and `.env` must exist at `/app/` at container start — use custom entrypoint
6. **ALB idle timeout**: Set to 300s+ for streaming AI responses
7. **RAG API**: Separate Python FastAPI service, deployed as sidecar in same task definition. The `-dev-lite` image is production-worthy for remote embeddings (includes `psycopg2-binary`, `pgvector`, `asyncpg`). Use the full image if local embedding models are needed.
8. **Resource contention**: Four sidecars (LibreChat + FerretDB + Redis + RAG API) share 4096 CPU / 8192 MB (default). FerretDB (~100 MB) and Redis (~30 MB) are lightweight, but LibreChat (Node.js) and RAG API (Python FastAPI) compete for CPU during concurrent chat + RAG load. See the Task Sizing Guide for scale recommendations.
9. **Single Aurora cluster**: Both FerretDB and RAG API connect to the same Aurora PG. Schema isolation keeps them separate (`documentdb_data` vs `public`), but memory contention is possible at low ACUs. Minimum 2 ACU (~4 GiB RAM) recommended for the combined workload.
10. **Bedrock model access**: Requesting model access in Bedrock is a manual step (AWS Console → Bedrock → Model access). Cannot be automated via CDK. Do this before deploying ApplicationStack to avoid IAM permission errors.
11. **Bedrock VPC endpoint**: `com.amazonaws.{region}.bedrock-runtime` (constructed from `Stack.of(self).region`) with Private DNS enabled. The AWS SDK in LibreChat auto-resolves `bedrock-runtime.{region}.amazonaws.com` to the VPC endpoint — no code changes needed. If Private DNS is not enabled, the SDK silently falls back to the public endpoint, defeating the purpose.
12. **Sonnet 4.5 param restriction**: Claude Sonnet 4.5 only accepts one of `temperature` or `top_p` per request, not both. If LibreChat sends both, the call may fail. Test streaming early; if it breaks, adjust the Bedrock provider config in LibreChat to drop one.
13. **NRP concurrency limits**: NRP imposes per-user concurrent request limits (e.g., qwen3: 16, gpt-oss: 16, gemma: 8). Under heavy multi-user load, users may see throttling errors. These are best-effort limits with no SLA.
14. **NRP model catalog rotates**: NRP's model list changes as new open-weight models emerge. The `evaluating` models (kimi, minimax-m2, olmo, glm-5, gemma-small) may change or be removed. Only `main` models are included in the config. Review periodically.
15. **NRP `dropParams`**: The custom endpoint config drops `stop`, `frequency_penalty`, and `presence_penalty` because NRP's vLLM backend may reject unsupported parameters. If a model supports these, you can re-enable them per-model.

### SSO / RBAC Caveats

16. **SAML attribute format varies by IdP**: CILogin and Ping may send group memberships as distinguished names (e.g., `CN=librechat-users,OU=Groups,DC=example,DC=com`), simple names (`librechat-users`), or a delimited list. The Pre Token Generation Lambda must parse the correct format. Inspect the Lambda's CloudWatch Logs during initial setup to see the raw SAML attribute value before writing the parsing logic.

17. **Cognito ⇄ SAML IdP certificate rotation**: If CILogin/Ping rotates their signing certificate and the metadata was configured via `MetadataURL`, Cognito picks up the change automatically. If static metadata XML was uploaded instead, update it manually via the Cognito console or `update-identity-provider` CLI before the old certificate expires.

18. **OpenID disables SAML in LibreChat**: LibreChat's codebase notes that "If OpenID is enabled, SAML authentication will be automatically disabled." This is not a concern — LibreChat only speaks OIDC (to Cognito). Cognito translates SAML to OIDC, so LibreChat never handles SAML directly.

19. **IdP-initiated login**: If users should start their session from the CILogin/Ping portal rather than navigating to LibreChat first, set `idp_initiated=True` on the SAML identity provider. The IdP must send a `RelayState` parameter pointing to `https://{DOMAIN_NAME}`.

20. **SAML Single Logout (SLO)**: If SLO is needed, both Cognito and the IdP must support it. Set `idp_signout=True` and ensure the IdP metadata includes a `<SingleLogoutService>` URL. LibreChat's `OPENID_USE_END_SESSION_ENDPOINT` should be set to `true`.

21. **Attribute mapping OIDs**: CILogin commonly uses OID-formatted attribute names (e.g., `urn:oid:0.9.2342.19200300.100.1.3` for email). Ping uses friendlier names (e.g., `mail`, `givenName`). Confirm the exact attribute names with your IdP admin — this is the most common integration stumbling block.

22. **Gap between SAML user creation and first login**: When a user authenticates via SAML for the first time, Cognito creates a user profile in the user pool and LibreChat creates a local user record. If the Pre Token Generation Lambda encounters an unexpected group attribute format, the user may be created without proper role mapping. Test with a representative user from each group before production rollout.

23. **No Cognito-native users**: The app client only exposes the SAML identity provider — Cognito-native user accounts cannot log in. All administration of who can access LibreChat happens in CILogin/Ping, not in the Cognito console. The Cognito "Users" tab will show auto-created federated profiles but these cannot be modified or used for direct login.

24. **Lambda cold start on first login**: The Pre Token Generation Lambda may have a ~1s cold start on the first authentication after idle. This adds negligible latency to the login flow. If it becomes a concern, configure the Lambda with `ProvisionedConcurrency=1`.

### Open Questions / Assumptions

25. **Disaster recovery**: This plan covers a single-region, single-account deployment. Multi-region Aurora DR is not addressed. If needed, add cross-region Aurora read replica and Route53 failover routing.
26. **Secret rotation**: Database passwords are created once and not rotated. For production, configure `aws secretsmanager rotate-secret` with a Lambda rotation function. Plan for connection interruption during rotation (LibreChat and FerretDB would need reconnection logic).
27. **Expected user count**: The architecture and sizing guide target 5–20 concurrent users. Validate against actual usage and adjust task size and Aurora ACU range accordingly.
28. **MeiliSearch + RabbitMQ**: If "Audio and search" features are needed, these services (mentioned in caveat #2) require additional infrastructure (MeiliSearch service + RabbitMQ broker) not covered here. Deploy separately or use managed alternatives (MeiliSearch Cloud, Amazon MQ).
29. **Image build strategy**: LibreChat container images are pulled from GHCR with pinned tags. The entrypoint script runs at container start (not baked into a custom image). If significant customization is needed, consider migrating to a custom Dockerfile built in CI.

---

## Cost Estimate

| Service | Est. Monthly (low usage) | Est. Monthly (medium usage) |
|---|---|---|
| ECS Fargate (2 × 4096/8192) | ~$120-160 | ~$240-320 |
| ALB | ~$20-25 | ~$25-35 |
| NAT Gateway (1) | ~$32-40 | ~$32-40 |
| VPC Endpoints | ~$7-15 | ~$15-25 |
| Aurora Serverless v2 (2.0-8 ACU) | ~$25-50 | ~$80-250 |
| S3 | ~$2-5 | ~$10-20 |
| **Cognito User Pool** (free tier: 50K MAU) | ~$0 | ~$0–5 |
| Secrets Manager | ~$4-6 | ~$6-12 |
| **Bedrock Sonnet 4.5** (pay-per-token) | ~$20-100 | ~$100-500 |
| **Bedrock VPC Endpoint** | ~$7 | ~$7 |
| WAF | ~$10-15 | ~$15-20 |
| CloudWatch Logs | ~$5-10 | ~$20-50 |
| Data Transfer | ~$5-20 | ~$20-100 |
| **TOTAL** (infra only, excl. Bedrock tokens) | **~$236-342/mo** | **~$456-857/mo** |
| Bedrock token costs (Sonnet 4.5: $3 input / $15 output per 1M tokens) | add $20-100 | add $100-500 |
| NRP model usage | Free (best-effort, no SLA) | Free |
| Redis sidecar | Included in ECS Fargate cost (negligible ~30 MB) | Included |
