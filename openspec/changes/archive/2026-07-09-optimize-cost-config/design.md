## Context

The AWS CDK application currently has hardcoded values for the number of NAT Gateways in the `NetworkStack` (3) and the minimum capacity for the ECS service in the `ApplicationStack` (2). These values are appropriate for production but result in unnecessary costs for development and staging environments.

## Goals / Non-Goals

**Goals:**
- Move the NAT Gateway count and ECS minimum capacity to the `Settings` class.
- Allow these values to be overridden via environment variables.
- Ensure the infrastructure remains compatible with the existing deployment pattern.

**Non-Goals:**
- Implementing a full-blown multi-environment config file system (we will stick to the existing `get_setting` approach in `settings.py`).
- Changing the maximum capacity or the auto-scaling thresholds.

## Decisions

### Use `Settings` class for configuration
**Decision**: Add new static properties to the `Settings` class in `librechat_cdk/config/settings.py`.
**Rationale**: This is consistent with how other settings (like `VPC_CIDR`, `AURORA_MIN_ACU`) are currently handled in the project.

### Default values
**Decision**: Set default values to the current hardcoded values (3 for NAT Gateways, 2 for ECS min capacity).
**Rationale**: This ensures that existing deployments are not accidentally downgraded if no environment variables are provided.

## Risks / Trade-offs

- **[Risk]** Reducing NAT Gateways to 1 in production could create a single point of failure for outbound traffic in that AZ.
- **[Mitigation]** The setting will be configurable; production environment variables should be explicitly set to 3.
- **[Risk]** Reducing ECS min capacity to 1 could lead to longer recovery times if the single task fails.
- **[Mitigation]** Use for non-prod environments only; production should maintain a minimum of 2 for high availability.
