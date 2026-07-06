## Design

This design outlines the technical approach to fixing security and configuration issues in the AWS CDK infrastructure.

### 1. IAM Least Privilege
In `application_stack.py`, the `ecs_task_role` currently uses `resources=["*"]`. This will be replaced by:
- **S3**: Use `uploads_bucket.bucket_arn` and `uploads_bucket.arn_for_objects("*")`.
- **Secrets Manager**: Use the `.attr_arn` of the specific secrets (JWT, DB Creds) created in the `DatabaseStack`.
- **Bedrock**: Use specific model ARNs.

### 2. Dynamic Configuration
In `application_stack.py`, replace `"TBD"` values in the ECS container environment:
- `OIDC_ISSUER` -> `f"https://cognito-idp.{self.region}.amazonaws.com/{self.user_pool.user_pool_id}"`
- `S3_BUCKET` -> `network.uploads_bucket.bucket_name`
- `FERRETDB_POSTGRES_URL` & `DB_HOST` -> Dynamic attributes from `database_stack`.

### 3. OAuth & OIDC Fixes
In `auth_stack.py`:
- Replace `librechat.example.com` with `Settings.DOMAIN_NAME`.
- Correct the OIDC issuer logic to provide the full regional URL.

### 4. Production Readiness
- **S3 Removal Policy**: Implement `RemovalPolicy.RETAIN` if the environment is production.
- **Lambda Layers**: Replace the hardcoded account ID in `database_stack.py` with a lookup or a configuration variable.

### 5. Hardening
- **Image Tags**: Update container definitions to use specific version tags instead of `:latest`.
- **Monitoring**: Remove the duplicate `sns_topic` action in `monitoring_stack.py`.
