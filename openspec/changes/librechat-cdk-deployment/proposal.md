## Why

Deploy LibreChat — an open-source AI chat platform — on AWS CDK to replace an existing DigitalOcean deployment. Moving to AWS provides managed PostgreSQL (Aurora Serverless v2 + pgvector), native IAM integration via Cognito/SAML, VPC isolation, and cost-effective scaling with ECS Fargate. FerretDB replaces MongoDB/DocumentDB as the document store, translating MongoDB wire protocol to PostgreSQL queries, eliminating a separate database engine.

## What Changes

- Create 4 CDK stacks: Network, Database, Auth, Application
- Deploy LibreChat + FerretDB + Redis + RAG API as sidecar containers in a single ECS Fargate task
- Use Aurora Serverless v2 PostgreSQL with pgvector for both FerretDB (document store) and RAG API (vector search)
- Add Cognito User Pool with SAML federation (CILogin/Ping) for SSO and RBAC
- Include ALB with WAF, Route53 DNS, ACM certificates, and S3 for file uploads
- Add monitoring: CloudWatch Dashboard, alarms, Container Insights, cdk-nag security validation

## Capabilities

### New Capabilities
- `network-infra`: VPC (3 AZs), subnets, NAT Gateway, VPC Endpoints (S3 Gateway, ECR, Secrets Manager, CloudWatch Logs, Bedrock Runtime), S3 buckets (uploads, logs)
- `aurora-database`: Aurora Serverless v2 PostgreSQL cluster with pgvector, Secrets Manager for credentials, Lambda Custom Resource for extension setup
- `cognito-auth`: Cognito User Pool, OIDC App Client, SAML IdP (CILogin/Ping), Pre Token Generation Lambda for SAML group→Cognito group mapping, Cognito groups (librechat-users, librechat-admins)
- `ecs-application`: ECS Fargate task definition with 4 sidecar containers (LibreChat, FerretDB, Redis, RAG API), ALB with ACM/SSL, WAF, Route53 A record, auto-scaling
- `monitoring`: CloudWatch Dashboard, alarms (CPU, ACU, 5xx, WAF blocked), Container Insights, cdk-nag security checks

### Modified Capabilities

<!-- No existing capabilities to modify -->

## Impact

- New CDK project at `librechat-cdk/` with `app.py`, 4 stack files, config/settings, Lambda functions, and tests
- Dependencies added: `aws-cdk-lib>=2.150.0`, `cdk-nag>=2.0.0`, `pytest>=8.0`
- External secrets must be created manually before deployment (ferretdb/rag credentials, NRP key, OIDC session secret)
- SAML IdP registration required post-deploy (manual step)
- Bedrock model access must be requested manually via AWS Console
- Existing DigitalOcean deployment remains unaffected until DNS cutover
