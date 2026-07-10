## Context

The current system uses a static secret for the database connection URL and only scales the ECS service based on CPU utilization. This can lead to deployment failures if the cluster endpoint changes and service instability if memory is exhausted before CPU thresholds are hit.

## Goals / Non-Goals

**Goals:**
- Automatically synchronize the Aurora cluster endpoint to the `/librechat/db/url` secret.
- Implement a memory-utilization-based auto-scaling policy for the LibreChat ECS service.

**Non-Goals:**
- Migrating the database to a different engine.
- Implementing complex custom metrics for scaling (sticking to standard CloudWatch metrics).

## Decisions

### Database Secret Synchronization
We will implement a synchronization mechanism to update the `/librechat/db/url` secret.
- **Approach**: Use the existing Custom Resource pattern (like the `PgVectorProvider`) to update the Secret's value whenever the `DatabaseCluster` endpoint changes.
- **Rationale**: This ensures that any change in the infrastructure (e.g., cluster replacement) is automatically reflected in the application's configuration without manual intervention.
- **Alternatives**: Using a Lambda function triggered by EventBridge or using the native Aurora Secret management (which only handles passwords, not the full connection URL).

### Memory-Based Scaling
We will add a Target Tracking Scaling policy for memory.
- **Approach**: Create a `cloudwatch.Alarm` for `MemoryUtilization` and associate it with an `aws_applicationautoscaling.ScalingPolicy`.
- **Rationale**: Memory exhaustion is a common failure mode for Node.js applications (like LibreChat). Scaling on memory complements the existing CPU scaling.
- **Alternatives**: Step scaling, but Target Tracking is simpler to maintain and generally sufficient for this load profile.

## Risks / Trade-offs

- **[Secret Propagation Delay]** $\rightarrow$ The Custom Resource updates the secret asynchronously; there may be a short window where the application sees the old endpoint during a cluster swap.
- **[Scaling Churn]** $\rightarrow$ Scaling on both CPU and Memory can lead to "flapping" if thresholds are too close. Mitigation: Set memory thresholds carefully (e.g., 80%) and ensure the cooldown period is adequate.
