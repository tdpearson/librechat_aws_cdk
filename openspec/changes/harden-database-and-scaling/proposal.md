## Why

The current infrastructure has two critical weaknesses: the database connection URL secret is a static random string instead of being linked to the cluster, and the ECS service only scales on CPU, leaving it vulnerable to memory-pressure related outages.

## What Changes

- Link `DbUrlSecret` to the Aurora cluster endpoint.
- Implement a memory-based scaling policy for the LibreChat ECS service.

## Capabilities

### New Capabilities
- `database-secret-sync`: Ensures DB connection secrets are always in sync with the cluster endpoint.
- `ecs-memory-scaling`: Allows the application to scale based on memory usage.

### Modified Capabilities

## Impact

`DatabaseStack` and `ApplicationStack`.
