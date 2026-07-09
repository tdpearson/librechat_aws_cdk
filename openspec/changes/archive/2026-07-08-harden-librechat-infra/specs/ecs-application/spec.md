# ecs-application

## Modified Requirements
- Shift from single-task isolation to multi-instance coordination via shared cache.
- Implement hardened security roles and secret injection.
- Correct WAF managed rule behavior.

## Specifications
- **Container Layout**: Remove the Redis sidecar container.
- **Coordination**: Update `REDIS_HOST` to point to the ElastiCache endpoint.
- **Security**: 
  - Assign separate `execution_role` and `task_role`.
  - Use `secrets` property for `FERRETDB_POSTGRES_URL`.
  - Restrict Bedrock IAM resources to specific model ARNs.
- **WAF**: Remove the explicit `block` action from the `ManagedRuleGroupStatement` to allow the managed rule's own logic to decide the action.
