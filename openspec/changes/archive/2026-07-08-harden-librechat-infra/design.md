## Context

The current LibreChat AWS deployment is a prototype that functions but contains critical architectural and security flaws. Specifically, Redis is deployed as a sidecar, limiting coordination to a single task instance. Database credentials are hardcoded in the source code, and the pgvector initialization Lambda is broken. The infrastructure also lacks high availability for outbound connectivity (single NAT Gateway) and uses a mixed IAM role pattern that violates the principle of least privilege.

## Goals / Non-Goals

**Goals:**
- Enable multi-instance coordination by moving Redis to a shared Amazon ElastiCache cluster.
- Eliminate hardcoded credentials by utilizing AWS Secrets Manager for secret injection into ECS.
- Fix the pgvector Lambda initialization flow to properly use the Custom Resource event payload.
- Harden the security posture by separating ECS Task and Task Execution roles.
- Improve network availability by deploying NAT Gateways across all Availability Zones.
- Implement explicit environment-based configuration (DEV vs PROD).

**Non-Goals:**
- Implement automated secret rotation.
- Configure multi-region disaster recovery.
- Migrate existing data from the prototype deployment.

## Decisions

1. **ElastiCache Serverless**: Use ElastiCache Serverless instead of a self-managed cluster. This aligns with the serverless architecture (Aurora Serverless, Fargate) and reduces operational overhead for a coordination cache.
2. **ECS Secret Injection**: Use `ecs.Secret.from_secrets_manager()` for the `FERRETDB_POSTGRES_URL` and other sensitive variables. This ensures secrets are only decrypted at the container runtime and are not visible in the AWS Console or via `describe-task` API calls.
3. **Lambda Event Payload**: Modify `pgvector_setup/index.py` to read `ClusterEndpoint` and `DBName` from the `event` dictionary. This fixes the disconnect between the `CustomResource` properties and the Lambda execution logic.
4. **Role Separation**: Define a dedicated `execution_role` (with `AmazonECSTaskExecutionRolePolicy`) for pulling images and uploading logs, and a separate `task_role` for application-level permissions (S3, Bedrock, Secrets Manager).
5. **Multi-AZ NAT**: Set `nat_gateways=3` in the `NetworkStack` to ensure that a single AZ failure does not disconnect private subnets in other AZs.
6. **Explicit Environment Flag**: Introduce an `ENVIRONMENT` variable in `settings.py`. All `RemovalPolicy` decisions and environment-specific resource sizing will be driven by this flag rather than magic strings like domain names.

## Risks / Trade-offs

- [Cost] ElastiCache Serverless introduces a base cost compared to a free sidecar. → Mitigation: The cost is justified by the requirement for multi-instance coordination and operational simplicity.
- [VPC Update Complexity] Changing the NAT Gateway count may trigger a replacement of the VPC or associated subnets. → Mitigation: Perform this change in a dedicated deployment cycle and verify connectivity before updating the application stack.
- [Cold Start/Permission Delay] Switching to Secrets Manager can occasionally introduce a slight delay in container startup. → Mitigation: Use ECS `stop_timeout` to allow graceful transitions.
- [Bedrock Rate Limits] Restricting to specific models may uncover rate limits faster if one model is overloaded. → Mitigation: Monitor Bedrock quotas and implement retries in the RAG API.
