## Why

`cdk synth` reports warnings regarding missing `circuitBreaker` and `minHealthyPercent` configurations for the LibreChat service. Without these, deployments may take up to 3 hours to fail on errors, and the service may experience downtime during updates because the default `minHealthyPercent` is 50%.

## What Changes

- Enable the deployment circuit breaker with rollback enabled for the `LibreChatService`.
- Increase `minHealthyPercent` to 100% to ensure service availability during deployments.

## Capabilities

### New Capabilities
- `ecs-deployment-optimization`: Ensure ECS Fargate service deployments are robust, fail fast on error, and maintain 100% availability during updates.

### Modified Capabilities

## Impact

- `librechat_cdk/stacks/application_stack.py`: Modified the `ApplicationLoadBalancedFargateService` instantiation.
