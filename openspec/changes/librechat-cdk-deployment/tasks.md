## 1. Project Setup

- [ ] 1.1 Create CDK project scaffold: `app.py`, `cdk.json`, `requirements.txt` with `aws-cdk-lib>=2.150.0`, `cdk-nag>=2.0.0`, `pytest>=8.0`
- [ ] 1.2 Create `librechat_cdk/` package with `__init__.py`, `config/settings.py`, `stacks/` package, `lambda/` package
- [ ] 1.3 Implement `config/settings.py` with context-based settings (DOMAIN_NAME, HOSTED_ZONE_ID, CERTIFICATE_ARN, VPC_CIDR, AURORA_MIN/Max ACU, ECS CPU/Memory, BEDROCK_REGION, Cognito/SAML settings)
- [ ] 1.4 Set up `app.py` with Tags, cdk-nag Aspects, and 4 stack instantiations

## 2. Network Stack

- [ ] 2.1 Create `NetworkStack` with VPC (10.0.0.0/16, 3 AZs, public/private/isolated subnets, 1 NAT Gateway)
- [ ] 2.2 Add VPC Endpoints: S3 Gateway, Interface Endpoints (ECR API, ECR DKR, Secrets Manager, CloudWatch Logs, Bedrock Runtime with Private DNS)
- [ ] 2.3 Create S3 uploads bucket with SSE-S3, versioning, public access blocked, lifecycle (Glacier 90d, delete 365d)
- [ ] 2.4 Create S3 logs bucket with SSE-S3, lifecycle (delete 365d)
- [ ] 2.5 Write cross-stack outputs to SSM Parameter Store (VPC ID, subnet IDs, SG IDs, bucket names)

## 3. Database Stack

- [ ] 3.1 Create `DatabaseStack` with Aurora Serverless v2 PostgreSQL cluster (2.0–8 ACU, backup 35d, deletion protection, Performance Insights)
- [ ] 3.2 Configure DB parameter group with `rds.force_ssl=1`
- [ ] 3.3 Create Secrets Manager secrets: `/librechat/jwt/secret`, `/librechat/jwt/refresh`, `/librechat/creds/key`
- [ ] 3.4 Implement pgvector Lambda (`lambda/pgvector_setup/`) with `psycopg2` layer, VPC placement in isolated subnets, SG rule for port 5432
- [ ] 3.5 Create Custom Resource in DatabaseStack that invokes pgvector Lambda to run `CREATE EXTENSION vector;`
- [ ] 3.6 Write cross-stack outputs to SSM Parameter Store (Aurora endpoint, port, SG ID)

## 4. Auth Stack

- [ ] 4.1 Create `AuthStack` with Cognito User Pool (self-sign-up disabled, email aliases, 12-char password policy, removal_policy=RETAIN)
- [ ] 4.2 Create Cognito App Client (authorization code + PKCE, scopes: openid/profile/email, callback/logout URLs, client secret, SAML-only IdP)
- [ ] 4.3 Create SAML Identity Provider (metadata URL, attribute mapping for email/given_name/family_name/custom:saml_groups, RSA_SHA256 signing)
- [ ] 4.4 Create Cognito domain with unique prefix
- [ ] 4.5 Implement Pre Token Generation Lambda (`lambda/saml_group_mapping/`) in Node.js 20.x with V2_0 trigger, group mapping logic, `group_mapping.json` config
- [ ] 4.6 Create Cognito groups: `librechat-users`, `librechat-admins` via `CfnUserPoolGroup`
- [ ] 4.7 Write cross-stack outputs (User Pool ID, App Client ID, OIDC Issuer URL, Client Secret ARN)

## 5. Application Stack

- [ ] 5.1 Create `ApplicationStack` with ECS Cluster (Container Insights enabled)
- [ ] 5.2 Create Fargate task definition (4096 CPU / 8192 MB, stop_timeout 60s, task role with S3/Secrets/Bedrock IAM policies)
- [ ] 5.3 Add LibreChat container (port 3080, env vars for OIDC, Bedrock, Redis, Mongo URI, secrets, custom entrypoint generating `librechat.yaml`)
- [ ] 5.4 Add FerretDB container (port 27017, PostgreSQL connection string from secrets, depends on Aurora connectivity)
- [ ] 5.5 Add Redis container (port 6379, `redis-server --save "" --appendonly no`)
- [ ] 5.6 Add RAG API container (port 8000, env vars for DB_HOST/PORT/POSTGRES_DB/USER, secrets for password, `PGVECTOR_CREATE_EXTENSION=False`)
- [ ] 5.7 Configure container dependencies (LibreChat depends on FerretDB HEALTHY)
- [ ] 5.8 Create ALB via `ApplicationLoadBalancedFargateService` with ACM certificate, HTTP→HTTPS redirect, 300s idle timeout, S3 access logs
- [ ] 5.9 Configure target group attributes (stickiness 1d, deregistration delay 300s, health check `GET /api/health` port 3080)
- [ ] 5.10 Create WAF WebACL (Core Rule Set, Known Bad Inputs, IP Reputation, Rate-based 2000/5min)
- [ ] 5.11 Add Route53 A record alias to ALB (import zone via `from_hosted_zone_attributes`)
- [ ] 5.12 Configure auto-scaling (min 2, max 10, CPU 70%, Memory 80%)

## 6. Lambda Functions

- [ ] 6.1 Finalize pgvector setup Lambda (`lambda/pgvector_setup/index.py`) with `psycopg2`, `CREATE EXTENSION vector IF NOT EXISTS`, VPC config
- [ ] 6.2 Finalize SAML group mapping Lambda (`lambda/saml_group_mapping/index.js`) with custom:saml_groups parsing, DN-to-name conversion, configurable group mapping
- [ ] 6.3 Create pre-deployment validation script (`scripts/validate_secrets.py`) that checks all required secrets exist before ApplicationStack deploy

## 7. Monitoring & Security

- [ ] 7.1 Create CloudWatch Dashboard with widgets for ECS CPU/Memory, Aurora ACU, ALB request count/latency/5xx, WAF blocked, task count
- [ ] 7.2 Create CloudWatch Alarms (ECS CPU >80%, Aurora ACU >6, ALB 5xx >10, WAF blocked >100) with SNS notifications
- [ ] 7.3 Ensure all Lambda and ECS log groups have 6-month retention

## 8. Tests

- [ ] 8.1 Write test for NetworkStack (VPC CIDR, subnet counts, NAT count, bucket encryption/versioning)
- [ ] 8.2 Write test for DatabaseStack (Aurora cluster config, deletion protection, secrets existence, SSL enforcement)
- [ ] 8.3 Write test for AuthStack (UserPool config, App Client OIDC settings, SAML IdP config, Lambda trigger)
- [ ] 8.4 Write test for ApplicationStack (container count, ALB config, WAF rules, auto-scaling, IAM scoped policies, container dependencies)

## 9. Documentation & Verification

- [ ] 9.1 Run `cdk synth` and verify no cdk-nag errors
- [ ] 9.2 Run `python -m pytest tests/ -v` and verify all tests pass
- [ ] 9.3 Verify deployment order in PLAN.md matches stack dependencies
