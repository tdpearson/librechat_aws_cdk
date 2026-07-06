# Spec: Production Readiness

## Requirements
- S3 buckets created for production must have `RemovalPolicy.RETAIN`.
- Hardcoded AWS Account IDs must be removed from the codebase.
- OAuth callback URLs must be derived from a configurable domain name.
