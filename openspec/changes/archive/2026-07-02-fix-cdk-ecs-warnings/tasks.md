## 1. Implementation

- [x] 1.1 Update ApplicationLoadBalancedFargateService constructor in librechat_cdk/stacks/application_stack.py to include `min_healthy_percent=100` and `circuit_breaker=ecs.DeploymentCircuitBreaker(rollback=True)`
- [x] 1.2 Remove the post-instantiation assignments for deployment_circuit_breaker and min_healthy_percent in librechat_cdk/stacks/application_stack.py

## 2. Verification

- [x] 2.1 Run `cdk synth` and verify that the circuitBreaker and minHealthyPercent warnings are no longer present.
