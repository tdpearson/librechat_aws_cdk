## Why

The current infrastructure has hardcoded values for the number of NAT Gateways and the minimum ECS task capacity, which leads to unnecessarily high costs in non-production environments (DEV/STAGING). Making these values configurable allows for optimized cost management per environment.

## What Changes

- Add `NAT_GATEWAYS` to `Settings` class (default: 3).
- Add `ECS_MIN_CAPACITY` to `Settings` class (default: 2).
- Update `NetworkStack` to use `Settings.NAT_GATEWAYS` instead of a hardcoded value of 3.
- Update `ApplicationStack` to use `Settings.ECS_MIN_CAPACITY` instead of a hardcoded value of 2.

## Capabilities

### New Capabilities
None

### Modified Capabilities
- `network-infra`: The number of NAT Gateways shall be configurable via settings.
- `ecs-application`: The minimum capacity of the ECS service shall be configurable via settings.

## Impact

- `librechat_cdk/config/settings.py`: Addition of new configuration settings.
- `librechat_cdk/stacks/network_stack.py`: Update to VPC NAT Gateway configuration.
- `librechat_cdk/stacks/application_stack.py`: Update to ECS service auto-scaling configuration.
