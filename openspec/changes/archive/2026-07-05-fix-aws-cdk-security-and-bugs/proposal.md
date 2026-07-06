## Why

The current AWS CDK infrastructure contains critical security vulnerabilities, including wildcard IAM permissions that violate the Principle of Least Privilege, and non-functional "TBD" placeholders and hardcoded values that prevent the application from starting and make it unsuitable for production deployment.

## What Changes

- **IAM Hardening**: Restrict S3, Secrets Manager, and Bedrock permissions from `resources=["*"]` to specific ARNs.
- **Configuration Fixes**: Replace "TBD" placeholders in environment variables with dynamic resource attributes (e.g., `.bucket_name`, `.user_pool_id`).
- **Environment Parameterization**: Replace hardcoded domains (`librechat.example.com`) and account IDs (`123456789012`) with configurable settings.
- **OIDC Fix**: Correct the OIDC Issuer URL to provide the full URL instead of just the user pool ID.
- **Production Safeguards**: Update S3 RemovalPolicy to `RETAIN` for production environments.
- **Stability**: Pin container images to specific version tags instead of `:latest`.
- **Cleanup**: Remove redundant SNS action in the monitoring stack.

## Capabilities

### New Capabilities
- `iam-least-privilege`: Ensures all ECS task roles are restricted to only the necessary resources.
- `dynamic-configuration`: Ensures all application environment variables are dynamically resolved from created resources.
- `production-readiness`: Ensures the infrastructure is configurable per environment and preserves critical data in production.
- `infrastructure-hardening`: Ensures deterministic deployments via image pinning and removes redundant configuration.

### Modified Capabilities
None.

## Impact

- `application_stack.py`: Significant changes to IAM roles and environment variable assignments.
- `auth_stack.py`: Changes to OAuth callback URLs and OIDC issuer.
- `database_stack.py`: Removal of hardcoded account ID in Lambda layer.
- `network_stack.py`: Update to S3 bucket removal policy.
- `monitoring_stack.py`: Removal of duplicate SNS action.
