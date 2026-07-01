# LibreChat AWS CDK Deployment Plan

## Architecture Overview

```
User → Route53 → ACM → WAF → ALB (SSL) → ECS Fargate (LibreChat + FerretDB + RAG sidecar)
                                                              ↓
                                                    Aurora PG/pgvector
                                                        (port 5432)
                                                              ↓
                                                         S3 (uploads)
```

```
Inside ECS Task:
┌──────────────────────────────────────┐
│  LibreChat ──MongoDB wire──▶FerretDB │
│  :3080               :27017          │
│                           │           │
│  RAG API ────PostgreSQL──┘           │
│  :8000            ↓                   │
└───────────────────┼───────────────────┘
                    │
                    ▼
           Aurora PG + pgvector
           ┌──────────────────────┐
           │ documentdb_data     │ ← FerretDB (LibreChat data)
           ├──────────────────────┤
           │ public schema       │ ← RAG API (vectors + metadata)
           └──────────────────────┘
```

All AWS services: ECS Fargate, S3, Aurora Serverless PostgreSQL + pgvector, ALB, WAF.
FerretDB runs as a sidecar translating MongoDB wire protocol to PostgreSQL queries — replaces DocumentDB entirely.

Throttling handled by WAF rate-based rules (no API Gateway). Single NAT Gateway for cost savings.

---

## Stack Organization (3 stacks)

| Stack | Resources |
|---|---|
| **NetworkStack** | VPC (3 AZs), subnets, 1 NAT Gateway, VPC Endpoints, S3 buckets |
| **DatabaseStack** | Aurora Serverless v2 PostgreSQL + pgvector, Secrets |
| **ApplicationStack** | ECS Cluster, Fargate Task Def (LibreChat + FerretDB + RAG sidecar), ALB, WAF |

Dependency: `NetworkStack → DatabaseStack → ApplicationStack`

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
  - Interface Endpoints: ECR API, ECR DKR, Secrets Manager, CloudWatch Logs, Bedrock Runtime (`com.amazonaws.us-east-1.bedrock-runtime`, Private DNS enabled)
- **S3**:
  - `uploads` bucket: Block public access, presigned URL strategy, CORS for LibreChat domain, lifecycle: Glacier @ 90d → delete @ 365d
  - `logs` bucket: ALB access logs, lifecycle: delete @ 365d

Constructs: `ec2.Vpc`, `ec2.GatewayVpcEndpoint`, `ec2.InterfaceVpcEndpoint`, `s3.Bucket`

---

## DatabaseStack

### Aurora Serverless PostgreSQL + pgvector
- `rds.DatabaseCluster` with Serverless v2
- Engine: Aurora PostgreSQL 15.5+
- Scaling: 2.0–8 ACU, auto-pause disabled (1 ACU = ~2 GiB RAM; combined FerretDB + RAG workloads need the headroom)
- pgvector extension enabled via Lambda Custom Resource (AwsCustomResource + psycopg2)
- Data API enabled
- Private isolated subnets, SG allows 5432 from ECS SG

### Secrets Manager
| Secret | Contents |
|---|---|
| `/librechat/aurora/credentials` | Aurora master user/password |
| `/librechat/ferretdb/credentials` | FerretDB PG user (limited to `documentdb_data` schema) |
| `/librechat/jwt/secret` | JWT_SECRET |
| `/librechat/jwt/refresh` | JWT_REFRESH_SECRET |
| `/librechat/creds/key` | CREDS_KEY |
| `/librechat/nrp/key` | NRP bearer token (generated at NRP portal) |

---

## ApplicationStack

### ECS Fargate
- **Cluster**: `ecs.Cluster`, container insights enabled
- **Task Definition**: `ecs.FargateTaskDefinition`, 2048 CPU / 4096 MB
- **Service**: `ecs_patterns.ApplicationLoadBalancedFargateService`
  - 2 tasks (min), auto-scale to 10 (CPU @ 70%, Memory @ 80%)
  - `assign_public_ip=False`
  - Health check: `GET /` port 3080

### Containers (sidecar pattern in one task definition)

**1. LibreChat** (`ghcr.io/danny-avila/librechat:latest`)
- Port 3080
- Env vars: `HOST`, `PORT`, `NODE_ENV`, `RAG_API_URL=http://localhost:8000`, `ENDPOINTS=bedrock,custom`, `BEDROCK_AWS_DEFAULT_REGION=us-east-1`
- Secrets: JWT_SECRET, JWT_REFRESH_SECRET, CREDS_KEY, NRP_API_KEY
- `MONGO_URI=mongodb://localhost:27017/librechat` — connects to FerretDB sidecar
- CloudWatch Logs stream: `librechat`
- Custom entrypoint generates `/app/librechat.yaml` including:
  - `fileStrategy: s3`
  - Bedrock endpoint with Sonnet 4.5 (explicit model list, no fetch)
  - NRP custom endpoint (explicit model list: qwen3, qwen3-small, gpt-oss, gemma; with dropParams)

**2. FerretDB** (`ghcr.io/ferretdb/ferretdb:latest`)
- Port 27017
- Env vars: `FERRETDB_POSTGRESQL_URL=postgres://<ferretdb_user>:<ferretdb_pass>@<aurora_endpoint>:5432/librechat` (constructed from secrets)
- No TLS required for localhost loopback
- CloudWatch Logs stream: `ferretdb`
- Translates LibreChat's MongoDB wire protocol to PostgreSQL queries
- Stores data in `documentdb_data` schema of Aurora PG
- Minimal resource footprint (~100 MB RAM, Go binary)

**3. RAG API** (`registry.librechat.ai/danny-avila/librechat-rag-api-dev-lite:latest`)
- Port 8000
- Env vars: `DB_HOST`, `DB_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `RAG_PORT`, `EMBEDDINGS_PROVIDER`, `EMBEDDINGS_MODEL`, `PGVECTOR_CREATE_EXTENSION=False` (extension pre-installed on Aurora)
- Secrets: POSTGRES_PASSWORD
- CloudWatch Logs stream: `rag_api`

### IAM
- **Task Role**:
  - S3 read/write on uploads bucket
  - Secrets Manager read on specific secrets
  - Bedrock: `bedrock:InvokeModel`, `bedrock:InvokeModelWithResponseStream`
    - Resource: `arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-sonnet-4-5-20250929-v1:0`
    - (Expand resource list when adding more models)
- **Execution Role**: ECR pull, CloudWatch Logs write

### ALB
- Created by `ApplicationLoadBalancedFargateService`
- ACM certificate, HTTP→HTTPS redirect
- Idle timeout: 300s (for streaming AI responses)
- Access logs to S3 logs bucket

### WAF
- `wafv2.CfnWebACL`, scope `REGIONAL`, associated with ALB
- Rules (in order):
  1. AWS Managed Core Rule Set (priority 0)
  2. Known Bad Inputs / SQLi / XSS (priority 10)
  3. IP Reputation List (priority 20)
  4. Rate-based: 2000 requests per 5-min per IP (priority 40, block action)

---

## CDK Project Layout

```
librechat-cdk/
├── app.py
├── cdk.json
├── requirements.txt
├── librechat_cdk/
│   ├── __init__.py
│   ├── stacks/
│   │   ├── __init__.py
│   │   ├── network_stack.py
│   │   ├── database_stack.py
│   │   └── application_stack.py
│   └── lambda/
│       └── pgvector_setup/
│           ├── index.py
│           └── requirements.txt
└── tests/
```

---

## Deployment Steps

```bash
# 1. Bootstrap CDK (one-time)
cdk bootstrap aws://ACCOUNT-NUMBER/us-east-1

# 2. Install dependencies
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. Configure settings in librechat_cdk/config/settings.py
#    (domain, CIDR ranges, instance sizes, etc.)

# 4. Request Bedrock model access
#    (AWS Console → Bedrock → Model access → Request Claude Sonnet 4.5)

# 5. Generate NRP API token at https://nrp.ai portal → LLM Token page

# 6. Create external secrets
aws secretsmanager create-secret --name /librechat/ferretdb/credentials \
    --secret-string '{"username":"ferretdb","password":"<generate-this>"}'
aws secretsmanager create-secret --name /librechat/nrp/key \
    --secret-string "<nrp-bearer-token>"

# 7. Deploy stacks in order
cdk deploy LibreChatNetwork
cdk deploy LibreChatDatabase   # ~25-30 min (Aurora)
cdk deploy LibreChatApplication

# 8. Configure DNS: Route53 alias → ALB DNS name
```

## Post-Deploy Manual Steps
1. Add AI provider keys via Secrets Manager if not done (NRP key)
2. Create initial admin account via LibreChat web UI
3. Verify Bedrock connection: start a chat using Sonnet 4.5 — confirm streaming works
4. Verify NRP connection: start a chat using qwen3 or gpt-oss
5. If Bedrock streaming fails, check for `temperature`/`top_p` conflict in LibreChat's Bedrock config (Sonnet 4.5 only accepts one)
6. Verify S3 file uploads work
7. Test RAG by uploading a document and querying

---

## Key Caveats

1. **FerretDB compatibility**: LibreChat team has validated all 29 Mongoose models and 98 custom indexes against FerretDB v2.7.0 (still the latest release). TTL indexes, sparse unique indexes, partialFilterExpression, `$lookup`, and Mongoose `populate()` all work. Production retry utilities exist for deadlock recovery. The LibreChat team actively maintains FerretDB compatibility with dedicated integration tests (`packages/data-schemas/misc/ferretdb/`). Recent PRs (#11769, #12736) have specifically fixed FerretDB/CosmosDB compatibility issues as they arise.
2. **✅ Change streams not used**: FerretDB does not implement MongoDB change streams, but LibreChat does not use them. Real-time AI response streaming uses SSE + Redis pub/sub (see `packages/api/src/stream/`). Audio and search use MeiliSearch + RabbitMQ. LibreChat's database access is standard CRUD (find, insert, update, delete, cursor pagination) — all fully supported by FerretDB. The LibreChat team actively maintains FerretDB compatibility with dedicated test suites (`packages/data-schemas/misc/ferretdb/*.spec.ts`).
3. **pgvector**: Requires Lambda Custom Resource to run `CREATE EXTENSION vector;` — cannot be done via CloudFormation alone. Set `PGVECTOR_CREATE_EXTENSION=False` on the RAG API container (extension pre-installed on Aurora).
4. **FerretDB translation overhead**: MongoDB wire protocol → PostgreSQL SQL adds sub-millisecond latency per query. LibreChat connects to FerretDB on localhost:27017 within the same task — no network hop.
5. **LibreChat config files**: `librechat.yaml` and `.env` must exist at `/app/` at container start — use custom entrypoint
6. **ALB idle timeout**: Set to 300s+ for streaming AI responses
7. **RAG API**: Separate Python FastAPI service, deployed as sidecar in same task definition. The `-dev-lite` image is production-worthy for remote embeddings (includes `psycopg2-binary`, `pgvector`, `asyncpg`). Use the full image if local embedding models are needed.
8. **Resource contention**: Three sidecars (LibreChat + FerretDB + RAG API) share 2048 CPU / 4096 MB. FerretDB is lightweight (~100 MB), but monitor under concurrent chat + RAG load.
9. **Single Aurora cluster**: Both FerretDB and RAG API connect to the same Aurora PG. Schema isolation keeps them separate (`documentdb_data` vs `public`), but memory contention is possible at low ACUs. Minimum 2 ACU (~4 GiB RAM) recommended for the combined workload.
10. **Bedrock model access**: Requesting model access in Bedrock is a manual step (AWS Console → Bedrock → Model access). Cannot be automated via CDK. Do this before deploying ApplicationStack to avoid IAM permission errors.
11. **Bedrock VPC endpoint**: `com.amazonaws.us-east-1.bedrock-runtime` with Private DNS enabled. The AWS SDK in LibreChat auto-resolves `bedrock-runtime.us-east-1.amazonaws.com` to the VPC endpoint — no code changes needed. If Private DNS is not enabled, the SDK silently falls back to the public endpoint, defeating the purpose.
12. **Sonnet 4.5 param restriction**: Claude Sonnet 4.5 only accepts one of `temperature` or `top_p` per request, not both. If LibreChat sends both, the call may fail. Test streaming early; if it breaks, adjust the Bedrock provider config in LibreChat to drop one.
13. **NRP concurrency limits**: NRP imposes per-user concurrent request limits (e.g., qwen3: 16, gpt-oss: 16, gemma: 8). Under heavy multi-user load, users may see throttling errors. These are best-effort limits with no SLA.
14. **NRP model catalog rotates**: NRP's model list changes as new open-weight models emerge. The `evaluating` models (kimi, minimax-m2, olmo, glm-5, gemma-small) may change or be removed. Only `main` models are included in the config. Review periodically.
15. **NRP `dropParams`**: The custom endpoint config drops `stop`, `frequency_penalty`, and `presence_penalty` because NRP's vLLM backend may reject unsupported parameters. If a model supports these, you can re-enable them per-model.

---

## Cost Estimate

| Service | Est. Monthly (low usage) | Est. Monthly (medium usage) |
|---|---|---|
| ECS Fargate (2 × 2048/4096) | ~$60-80 | ~$150-200 |
| ALB | ~$20-25 | ~$25-35 |
| NAT Gateway (1) | ~$32-40 | ~$32-40 |
| VPC Endpoints | ~$7-15 | ~$15-25 |
| Aurora Serverless v2 (2.0-8 ACU) | ~$25-50 | ~$80-250 |
| S3 | ~$2-5 | ~$10-20 |
| Secrets Manager | ~$4-6 | ~$6-12 |
| **Bedrock Sonnet 4.5** (pay-per-token) | ~$20-100 | ~$100-500 |
| **Bedrock VPC Endpoint** | ~$7 | ~$7 |
| WAF | ~$10-15 | ~$15-20 |
| CloudWatch Logs | ~$5-10 | ~$20-50 |
| Data Transfer | ~$5-20 | ~$20-100 |
| **TOTAL** (infra only, excl. Bedrock tokens) | **~$176-272/mo** | **~$386-762/mo** |
| Bedrock token costs (Sonnet 4.5: $3 input / $15 output per 1M tokens) | add $20-100 | add $100-500 |
| NRP model usage | Free (best-effort, no SLA) | Free |
