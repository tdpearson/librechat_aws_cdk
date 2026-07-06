## ADDED Requirements

### Requirement: Deployment Circuit Breaker
The ECS service SHALL be configured with a deployment circuit breaker enabled with rollback active.

#### Scenario: Deployment failure detection
- **WHEN** a new version of the service is deployed and tasks fail to reach a steady state
- **THEN** ECS SHALL stop the deployment and automatically rollback to the last healthy version.

### Requirement: High Availability during Deployment
The ECS service SHALL maintain 100% of the desired task count during deployments.

#### Scenario: Rolling update availability
- **WHEN** a deployment is triggered
- **THEN** ECS SHALL start new tasks and verify their health before terminating any existing healthy tasks.
