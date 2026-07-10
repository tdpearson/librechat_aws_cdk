## Why

The current specifications diverge from the implemented codebase in several key areas, creating a gap between the documented requirements and the actual infrastructure. Specifically, Cognito callback URLs, database secret paths, and the Redis implementation in the specs do not match the code. Additionally, the monitoring stack lacks required security checks (cdk-nag) and full tagging compliance. This change synchronizes the source of truth and implements the missing security/governance requirements.

## What Changes

- **Cognito Auth**: Update the spec to reflect the actual callback URL used by LibreChat.
- **Aurora Database**: Update the spec to reflect the correct master secret path and PostgreSQL version.
- **ECS Application**: Update the architecture spec to remove the Redis sidecar requirement and replace it with ElastiCache Serverless.
- **Monitoring**: Update the spec to include `cdk-nag` AWS Solutions checks and full project tagging.
- **Implementation**: Add `cdk-nag` to the CDK app and apply missing tags in `app.py`.

## Capabilities

### New Capabilities
None.

### Modified Capabilities
- `cognito-auth`: Update OIDC callback URL requirement.
- `aurora-database`: Update DB master secret path and engine version requirements.
- `ecs-application`: Update container architecture requirements to use ElastiCache Serverless.
- `monitoring`: Add `cdk-nag` and mandatory tagging requirements.

## Impact

- `openspec/specs/` (All 5 spec files modified)
- `app.py` (Integration of cdk-nag and tagging)
- `librechat_cdk/stacks/monitoring_stack.py` (Verification of monitoring requirements)
