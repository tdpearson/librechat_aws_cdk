## ADDED Requirements

### Requirement: ECS Fargate task with 3 sidecar containers
The system SHALL create an ECS Fargate task definition running LibreChat (port 3080), FerretDB (port 27017), and RAG API (port 8000) as sidecar containers, utilizing an external ElastiCache Serverless Redis cluster (port 6379), sharing 4096 CPU / 8192 MB memory.

#### Scenario: Task definition has 3 containers
- **WHEN** ApplicationStack synthesizes
- **THEN** the task definition has 3 container definitions: librechat, ferretdb, and rag_api

### Requirement: LibreChat configured with OIDC and Bedrock
LibreChat SHALL be configured with OIDC env vars from AuthStack (client ID, client secret, issuer URL, session secret), Bedrock region, Redis URI, and a custom entrypoint that generates `librechat.yaml`.

#### Scenario: LibreChat container has correct env vars
- **WHEN** ApplicationStack synthesizes
- **THEN** the LibreChat container definition includes OPENID_CLIENT_ID, OPENID_ISSUER, REDIS_URI, BEDROCK_AWS_DEFAULT_REGION, and MONGO_URI=mongodb://localhost:27017/librechat

### Requirement: ALB with SSL, WAF, and Route53
The system SHALL create an ALB with ACM certificate (DNS validation via Route53), HTTP→HTTPS redirect, 300s idle timeout, WAF (Core Rule Set + rate limiting), and a Route53 A record alias to the ALB.

#### Scenario: ALB and DNS are configured
- **WHEN** ApplicationStack synthesizes
- **THEN** an ALB exists with ACM certificate, HTTP→HTTPS redirect, WAF WebACL associated, and a Route53 A record aliased to the ALB DNS name

### Requirement: Auto-scaling with health checks
The system SHALL configure ECS service auto-scaling from a configurable minimum (default 2) to 10 tasks based on CPU at 70% and memory at 80%, with a health check against `/api/health` on port 3080.

#### Scenario: Auto-scaling is configured
- **WHEN** ApplicationStack synthesizes
- **THEN** the ECS service has a minimum task count matching the configured setting, max 10 tasks, with CPU and memory target tracking policies

### Requirement: IAM least-privilege roles
The task role SHALL have scoped permissions: S3 read/write on uploads bucket, Secrets Manager read on specific secrets, Bedrock InvokeModel on Claude Sonnet resource.

#### Scenario: IAM policies are scoped
- **WHEN** ApplicationStack synthesizes
- **THEN** the task role policy statements have specific resource ARNs (not wildcards)

### Requirement: Container startup ordering
The system SHALL configure container dependencies so LibreChat waits for FerretDB health, and FerretDB connects to Aurora PostgreSQL with TLS.

#### Scenario: Container dependencies are set
- **WHEN** ApplicationStack synthesizes
- **THEN** LibreChat has a container dependency on FerretDB with condition HEALTHY
