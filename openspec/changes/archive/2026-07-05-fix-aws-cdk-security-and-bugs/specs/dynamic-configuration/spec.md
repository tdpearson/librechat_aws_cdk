# Spec: Dynamic Configuration

## Requirements
- No environment variable in the ECS task definition should have a hardcoded "TBD" value.
- All infrastructure-dependent values must be passed via CDK attributes.
