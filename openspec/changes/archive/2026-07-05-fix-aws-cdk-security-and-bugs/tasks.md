# Tasks

- [x] Task 1: Restrict IAM policies for S3, Secrets, and Bedrock in `application_stack.py` (Capability: iam-least-privilege)
- [x] Task 2: Replace "TBD" environment variables with resource attributes in `application_stack.py` (Capability: dynamic-configuration)
- [x] Task 3: Parameterize OAuth URLs using `Settings.DOMAIN_NAME` in `auth_stack.py` (Capability: production-readiness)
- [x] Task 4: Fix OIDC Issuer URL in `auth_stack.py` (Capability: dynamic-configuration)
- [x] Task 5: Remove hardcoded account ID from Lambda layer in `database_stack.py` (Capability: production-readiness)
- [x] Task 6: Update S3 RemovalPolicy for production in `network_stack.py` (Capability: production-readiness)
- [x] Task 7: Pin container image tags in `application_stack.py` (Capability: infrastructure-hardening)
- [x] Task 8: Remove duplicate SNS action in `monitoring_stack.py` (Capability: infrastructure-hardening)
- [x] Task 9: Run `cdk synth` to verify no synthesis errors.
