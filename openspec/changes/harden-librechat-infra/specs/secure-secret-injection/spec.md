# secure-secret-injection

## Requirements
- Sensitive database credentials must not be stored in plaintext in the source code or environment variables.
- Secrets must be decrypted at runtime by the ECS agent.

## Specifications
- **Source**: AWS Secrets Manager.
- **Injection Method**: Use `aws_ecs.Secret.from_secrets_manager()` within the `ContainerDefinition`.
- **Target Variables**: `FERRETDB_POSTGRES_URL` (for FerretDB container) and others as identified in `ApplicationStack`.
