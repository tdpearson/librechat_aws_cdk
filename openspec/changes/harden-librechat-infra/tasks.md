## 1. Configuration & Settings

- [ ] 1.1 Add `ENVIRONMENT` (DEV/PROD) flag to `librechat_cdk/config/settings.py`
- [ ] 1.2 Add `ELASTICACHE_CONFIG` settings to `settings.py`
- [ ] 1.3 Update `RemovalPolicy` in `NetworkStack` to use the `ENVIRONMENT` flag

## 2. Network Hardening

- [ ] 2.1 Update `NetworkStack` to use `nat_gateways=3`
- [ ] 2.2 Create Security Group for ElastiCache with ingress on port 6379 from ECS tasks

## 3. Database & Initialization Fixes

- [ ] 3.1 Update `DatabaseStack` to ensure database password secret is accessible by ECS Task Role
- [ ] 3.2 Fix `lambda/pgvector_setup/index.py` to read `ClusterEndpoint` and `DBName` from `event`
- [ ] 3.3 Verify `pgvector` installation via a manual Lambda test or CDK deploy

## 4. Application Hardening

- [ ] 4.1 Split `LibreChatTaskRole` into `TaskRole` and `TaskExecutionRole` in `ApplicationStack`
- [ ] 4.2 Implement `ecs.Secret.from_secrets_manager()` for `FERRETDB_POSTGRES_URL`
- [ ] 4.3 Restrict Bedrock IAM permissions to a specific list of foundation models
- [ ] 4.4 Correct WAF `ManagedRuleGroupStatement` by removing explicit `block` action

## 5. Cache Migration

- [ ] 5.1 Create `ElastiCache` Serverless cluster in `ApplicationStack` (or a new CacheStack)
- [ ] 5.2 Remove the Redis sidecar container from the `FargateTaskDefinition`
- [ ] 5.3 Update `librechat_container` environment `REDIS_HOST` to use ElastiCache endpoint

## 6. Verification & Testing

- [ ] 6.1 Run `cdk synth` to verify no type errors or cdk-nag warnings
- [ ] 6.2 Deploy infrastructure and verify `pgvector` extension is active
- [ ] 6.3 Verify multi-instance coordination by scaling ECS service to 2+ tasks and checking session persistence
- [ ] 6.4 Verify that no secrets are visible in the ECS Task environment variables in the AWS Console
