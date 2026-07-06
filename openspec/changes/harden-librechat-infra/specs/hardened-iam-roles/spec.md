# hardened-iam-roles

## Requirements
- Separate the permissions required by the ECS agent (execution) from the permissions required by the application code (task).
- Adhere to the principle of least privilege.

## Specifications
- **Execution Role**:
  - Trusted Entity: `ecs-tasks.amazonaws.com`
  - Managed Policy: `AmazonECSTaskExecutionRolePolicy`
  - Purpose: Image pulling, CloudWatch logging.
- **Task Role**:
  - Trusted Entity: `ecs-tasks.amazonaws.com`
  - Custom Policies: S3 access, Secrets Manager access, specific Bedrock model invocation.
  - Purpose: Application business logic.
