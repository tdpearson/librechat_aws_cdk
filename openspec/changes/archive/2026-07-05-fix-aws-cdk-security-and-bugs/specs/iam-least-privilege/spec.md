# Spec: IAM Least Privilege

## Requirements
- No IAM policy in the application stack should use `resources=["*"]`.
- S3 access must be limited to the project's own buckets.
- Secrets Manager access must be limited to the project's own secrets.
- Bedrock access must be limited to used model ARNs.
