## Why

The `cdk synth` process emitted several warnings indicating suboptimal configurations for cross-stack references, RDS Performance Insights, and ECS deployment stability. Addressing these improves infrastructure flexibility, monitoring visibility, and deployment reliability.

## What Changes

- Update `cdk.json` to set `@aws-cdk/core:defaultCrossStackReferences` to `weak` to avoid tight coupling between stacks.
- Enable Performance Insights specifically for the RDS writer instance in the database stack.
- Enable the `circuitBreaker` property on the ECS service to ensure faster failure detection and automatic rollback.
- Configure `minHealthyPercent` to 100% for the ECS service to maintain full capacity during deployments.

## Capabilities

### New Capabilities
- `cdk-configuration`: Configuration of global CDK feature flags in `cdk.json`.
- `database-perf-insights`: Enabling performance monitoring for the primary database instance.
- `ecs-deployment-stability`: Implementation of circuit breakers and health percentage constraints for ECS services.

### Modified Capabilities
None.

## Impact

- `cdk.json`: Modified context settings.
- `librechat_cdk/stacks/database_stack.py`: Modification to RDS instance properties.
- `librechat_cdk/stacks/application_stack.py`: Modification to ECS service properties.
