## Context

The `LibreChatService` is implemented using the `ApplicationLoadBalancedFargateService` construct from `aws-cdk-lib.aws-ecs-patterns`. Currently, the `deployment_circuit_breaker` and `min_healthy_percent` properties are being assigned to the resulting service object after the construct has been instantiated. This triggers CDK Construct Annotations warnings and may lead to sub-optimal deployment behavior.

## Goals / Non-Goals

**Goals:**
- Resolve the `cdk synth` warnings by moving configuration to the constructor.
- Enable the ECS Deployment Circuit Breaker to fail fast and rollback on failure.
- Ensure 100% availability during deployments by setting `minHealthyPercent` to 100.

**Non-Goals:**
- Changing the desired count of tasks.
- Modifying the load balancer or target group configurations.

## Decisions

- **Move properties to constructor**: By passing `circuit_breaker` and `min_healthy_percent` as props to `ApplicationLoadBalancedFargateService`, we satisfy the construct's expectations and ensure the cloud formation template is generated with these values from the start.
- **Enable Rollback**: `ecs.DeploymentCircuitBreaker(rollback=True)` is chosen to minimize downtime by automatically reverting to the previous stable version upon deployment failure.
- **Set minHealthyPercent to 100**: This ensures that the new version of the service is fully healthy before the old version is drained and terminated.

## Risks / Trade-offs

- **Cluster Capacity**: Setting `min_healthy_percent=100` means that during a deployment, ECS will attempt to run an extra task. If the cluster is at absolute maximum capacity, the deployment might stall.
- **Mitigation**: Monitor cluster capacity and ensure Auto Scaling is configured to handle temporary spikes during deployments.
