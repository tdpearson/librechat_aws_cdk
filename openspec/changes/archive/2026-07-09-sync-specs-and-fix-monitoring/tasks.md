## 1. Spec Synchronization

- [x] 1.1 Update `openspec/specs/cognito-auth/spec.md` callback URL to `/oauth/openid/callback`.
- [x] 1.2 Update `openspec/specs/aurora-database/spec.md` PostgreSQL version to `15.4` and master secret to `/librechat/db/master`.
- [x] 1.3 Update `openspec/specs/ecs-application/spec.md` to replace Redis sidecar with ElastiCache Serverless.

## 2. Security and Governance Implementation

- [x] 2.1 Add `cdk-nag` to project dependencies.
- [x] 2.2 Implement `AwsSolutionsChecks` Aspect in `app.py`.
- [x] 2.3 Apply `ManagedBy=CDK` tag and synchronize `Environment` tag in `app.py`.

## 3. Verification

- [x] 3.1 Run `cdk synth` and review `cdk-nag` output for high-priority warnings.
- [x] 3.2 Verify that all resources in the synthesized template possess the required tags.
