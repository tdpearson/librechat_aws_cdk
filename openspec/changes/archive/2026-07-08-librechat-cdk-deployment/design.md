## Context

Deploying LibreChat on AWS CDK with 4 stacks: NetworkStack, DatabaseStack, AuthStack, ApplicationStack. The application runs as 4 sidecar containers (LibreChat, FerretDB, Redis, RAG API) in a single ECS Fargate task. PostgreSQL is provided by Aurora Serverless v2 with pgvector extension. SSO uses Cognito User Pool with SAML federation to CILogin/Ping. All cross-stack values flow through SSM Parameter Store (not CloudFormation exports).

## Goals / Non-Goals

**Goals:**
- Fully automated CDK deployment of LibreChat on AWS
- SSO via Cognito/SAML with RBAC (librechat-users, librechat-admins)
- Secure VPC with private subnets for ECS and isolated subnets for Aurora
- Managed PostgreSQL with FerretDB as MongoDB wire protocol translator
- WAF protection, ACM/SSL, Route53 DNS
- Monitoring dashboard and CloudWatch alarms
- cdk-nag security validation

**Non-Goals:**
- Multi-region disaster recovery
- MeiliSearch or RabbitMQ (audio/search features)
- Secret rotation automation
- CI/CD pipeline (manual deploy, GitHub Actions noted as optional)
- Custom Docker image builds (uses pinned upstream images)

## Decisions

1. **Stack split (4 stacks)**: Network → Database → Application + Auth (parallel). Auth has no infrastructure deps, can deploy alongside Network/Database. SSM Parameter Store used instead of CloudFormation exports for cross-stack values (10,000 vs 200 limit).

2. **FerretDB over DocumentDB**: FerretDB runs as sidecar (no separate service), translates MongoDB wire to PostgreSQL, eliminates DocumentDB cost/complexity. LibreChat team actively validates compatibility.

3. **Single Aurora cluster for both FerretDB and RAG**: Schema isolation (`documentdb_data` vs `public`) keeps concerns separate. Single cluster reduces cost vs separate databases.

4. **pgvector via Lambda Custom Resource**: `AwsCustomResource` doesn't support VPC placement. Dedicated Lambda with `psycopg2` running `CREATE EXTENSION vector;` is required.

5. **SAML→OIDC bridge via Cognito**: Cognito translates SAML to OIDC so LibreChat never handles SAML directly. Pre Token Generation Lambda maps SAML group attributes to `cognito:groups` claim for RBAC.

6. **Sidecar pattern (single task)**: All 4 containers share one task definition, reducing cost and network complexity. Redis is in-memory pub/sub only (no persistence). FerretDB connects to Aurora over the network.

7. **Custom entrypoint for LibreChat**: Generates `librechat.yaml` config at runtime from env vars (S3 bucket, Bedrock region, endpoints) — avoids baking config into images.

8. **ALB idle timeout 300s**: Supports SSE streaming for AI responses. Deregistration delay 300s for zero-downtime rolling deploys.

## Risks / Trade-offs

- [Resource contention] 4 sidecars share 4096/8192 CPU/Mem — LibreChat and RAG API compete under load. Mitigation: task sizing guide with options up to 8192/16384, consider splitting into separate tasks for heavy RAG usage.
- [FerretDB translation overhead] MongoDB→PostgreSQL adds sub-ms latency per query. Mitigation: all FerretDB traffic is localhost within task, no network hop.
- [SAML attribute variance] CILogin and Ping use different attribute formats (OID vs friendly names, DN vs simple group names). Mitigation: Lambda logs raw attributes on first login, parsing is configurable via `group_mapping.json`.
- [Aurora cold start] Serverless v2 can scale up slowly under sudden load. Mitigation: min 2 ACU, auto-pause disabled.
- [Manual secrets] 3 secrets must exist before ApplicationStack deploy (ferretdb, rag, nrp). Mitigation: pre-deploy validation script.
- [Bedrock model access] Manual step in AWS Console, cannot be automated. Mitigation: document prominently in deploy steps.
