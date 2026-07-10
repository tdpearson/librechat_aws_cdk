## MODIFIED Requirements

### Requirement: Auto-scaling with health checks
The system SHALL configure ECS service auto-scaling from a configurable minimum (default 2) to 10 tasks based on CPU at 70% and memory at 80%, with a health check against `/api/health` on port 3080.

#### Scenario: Auto-scaling is configured
- **WHEN** ApplicationStack synthesizes
- **THEN** the ECS service has a minimum task count matching the configured setting, max 10 tasks, with CPU and memory target tracking policies
