## ADDED Requirements

### Requirement: Deployment Circuit Breaker
The ECS Service MUST be configured with a deployment circuit breaker enabled and set to roll back automatically on failure.

#### Scenario: Circuit breaker check
- **WHEN** `cdk synth` is executed
- **THEN** no warning regarding "Enable the 'circuitBreaker' property" is emitted.

### Requirement: Minimum Healthy Percent
The ECS Service MUST be configured with a `minHealthyPercent` of 100% to maintain availability during deployments.

#### Scenario: Min healthy percent check
- **WHEN** `cdk synth` is executed
- **THEN** no warning regarding "minHealthyPercent has not been configured" is emitted.
