## 1. CDK Global Configuration

- [x] 1.1 Update `cdk.json` to include `"@aws-cdk/core:defaultCrossStackReferences": "weak"` in the context section.

## 2. Database Stack Updates

- [x] 2.1 In `librechat_cdk/stacks/database_stack.py`, find the writer instance configuration and set `enable_performance_insights=True`.

## 3. Application Stack Updates

- [x] 3.1 In `librechat_cdk/stacks/application_stack.py`, add `circuit_breaker=ecs.DeploymentCircuitBreaker(enable=True, rollback=True)` to the ECS Service definition.
- [x] 3.2 In `librechat_cdk/stacks/application_stack.py`, set `min_healthy_percent=100` on the ECS Service definition.

## 4. Verification

- [x] 4.1 Run `cdk synth` and verify that the four identified warnings have disappeared.
