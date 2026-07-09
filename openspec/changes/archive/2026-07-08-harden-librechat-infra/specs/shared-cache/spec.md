# shared-cache

## Requirements
- Provide a shared Redis instance accessible by all running instances of the LibreChat application.
- Support session coordination and caching to ensure consistency across multiple Fargate tasks.
- Minimize operational overhead.

## Specifications
- **Service**: Amazon ElastiCache for Redis.
- **Mode**: Serverless.
- **Access Control**: Security group allowing ingress on port 6379 from the ECS Task security group.
- **Connectivity**: End-point must be provided to the `LibreChat` container via the `REDIS_HOST` environment variable.
