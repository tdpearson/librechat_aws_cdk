## Why

Transition the LibreChat AWS infrastructure from a prototype state to a production-ready configuration. The current deployment contains critical security vulnerabilities (hardcoded passwords), reliability risks (ephemeral Redis coordination, single NAT gateway), and broken initialization logic (PgVector Lambda) that must be resolved before production use.

## What Changes

- **BREAKING**: Replace the Redis sidecar container with Amazon ElastiCache to enable session coordination across multiple Fargate instances.
- **SECURITY**: Remove hardcoded database passwords from `ApplicationStack` and implement `ecs.Secret.from_secrets_manager()` injection.
- **SECURITY**: Separate the ECS Task Role from the Task Execution Role to adhere to the principle of least privilege.
- **SECURITY**: Restrict Bedrock IAM permissions from `foundation-model/*` to only the specific models required by the application.
- **FIX**: Update `PgVectorSetupLambda` to correctly read configuration from the `event` payload instead of `os.environ`.
- **RELIABILITY**: Increase the number of NAT Gateways to 3 (one per AZ) to eliminate a single point of failure for outbound connectivity.
- **CLEANUP**: Replace fragile domain-name based environment detection with an explicit `ENVIRONMENT` (DEV/PROD) setting in `Settings`.
- **FIX**: Correct the WAF Managed Rule configuration by removing the explicit `block` action that overrides managed rule logic.

## Capabilities

### New Capabilities
- `shared-cache`: Implementation of Amazon ElastiCache for Redis to provide shared session storage and coordination.
- `secure-secret-injection`: Integration of ECS containers with AWS Secrets Manager for sensitive environment variables.
- `hardened-iam-roles`: Implementation of separate roles for ECS Task Execution and Application Tasks.
- `fixed-vector-init`: A functional custom resource flow for initializing the pgvector extension in Aurora.

### Modified Capabilities
- `network-infra`: Updated to support multi-AZ NAT Gateways and explicit environment flags.
- `ecs-application`: Modified to remove Redis sidecar and implement hardened IAM and secret injection.

## Impact

- `librechat_cdk/stacks/application_stack.py`: Container definitions, IAM roles, and WAF config.
- `librechat_cdk/stacks/network_stack.py`: VPC NAT Gateway count and environment logic.
- `librechat_cdk/stacks/database_stack.py`: Secret management and Lambda triggering.
- `librechat_cdk/lambda/pgvector_setup/index.py`: Lambda handler logic.
- `librechat_cdk/config/settings.py`: Introduction of `ENVIRONMENT` flag and ElastiCache settings.
