## Context

The current CDK deployment configuration for LibreChat has several suboptimal settings that generate warnings during `cdk synth`. These include the default strong cross-stack reference strength, mismatched Performance Insights settings on the Aurora writer instance, and missing ECS deployment stability configurations (`circuitBreaker` and `minHealthyPercent`).

## Goals / Non-Goals

**Goals:**
- Resolve all current `cdk synth` warnings related to cross-stack references, RDS Performance Insights, and ECS service configuration.
- Improve the safety and speed of ECS deployments by implementing circuit breakers.
- Ensure zero capacity loss during ECS rolling updates by setting `minHealthyPercent` to 100%.
- Decouple stacks using weak cross-stack references to simplify future infrastructure updates.

**Non-Goals:**
- Redesigning the overall infrastructure architecture.
- Modifying database schemas or application code.
- Changing the deployment pipeline toolchain.

## Decisions

### Weak Cross-Stack References
- **Decision**: Set `@aws-cdk/core:defaultCrossStackReferences` to `weak` in `cdk.json`.
- **Rationale**: Strong references use CloudFormation Exports, which create rigid dependencies that prevent modifying or deleting producer stacks until all consumer stacks are updated. Weak references reduce this coupling.

### Explicit Performance Insights for Writer
- **Decision**: Set `enable_performance_insights=True` on the RDS Cluster Writer instance.
- **Rationale**: While enabled at the cluster level, the writer instance's configuration was overriding this. Enabling it explicitly ensures that the primary node's performance is tracked.

### ECS Deployment Circuit Breaker
- **Decision**: Set `circuit_breaker=ecs.DeploymentCircuitBreaker(enable=True, rollback=True)`.
- **Rationale**: This prevents "hanging" deployments by failing fast if tasks cannot reach a steady state and automatically rolling back to the previous healthy version.

### ECS Minimum Healthy Percent
- **Decision**: Set `min_healthy_percent=100`.
- **Rationale**: This ensures that the full desired capacity of the service is maintained throughout the deployment process, avoiding potential latency or availability issues.

## Risks / Trade-offs

- [Capacity usage during deployment] → Since `min_healthy_percent` is 100% and `maxHealthyPercent` defaults to 200%, ECS will spin up new tasks before terminating old ones. This temporarily increases resource usage in the cluster.
- [Weak references resolution] → Weak references mean that if a producer stack is deleted, the consumer stack will fail at runtime (or during a subsequent update) rather than being blocked by CloudFormation. This is generally preferred for flexibility but requires a coordinated update process for deletions.
