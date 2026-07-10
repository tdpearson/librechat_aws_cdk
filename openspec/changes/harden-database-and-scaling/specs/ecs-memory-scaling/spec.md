## ADDED Requirements

### Requirement: ECS Memory-Based Auto-Scaling
The LibreChat ECS service SHALL automatically scale the number of tasks based on memory utilization to prevent Out-of-Memory (OOM) crashes.

#### Scenario: High Memory Usage
- **WHEN** the average memory utilization across the service tasks exceeds 80% for a sustained period
- **THEN** the service SHALL increase the task count up to the defined maximum capacity.

#### Scenario: Low Memory Usage
- **WHEN** the average memory utilization across the service tasks falls below 30%
- **THEN** the service SHALL decrease the task count down to the defined minimum capacity.
