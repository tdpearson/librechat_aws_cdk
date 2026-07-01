## ADDED Requirements

### Requirement: CloudWatch Dashboard
The system SHALL create a CloudWatch Dashboard with widgets for ECS CPU/Memory, Aurora ACU utilization, ALB request count/latency/5xx, WAF blocked requests, and ECS task count.

#### Scenario: Dashboard is created
- **WHEN** ApplicationStack synthesizes
- **THEN** a CloudWatch Dashboard exists with widgets covering ECS, Aurora, ALB, and WAF metrics

### Requirement: CloudWatch Alarms
The system SHALL create CloudWatch Alarms for ECS CPU >80% (5 min), Aurora ACU >6 (10 min), ALB 5xx >10 (5 min), and WAF blocked >100 (5 min), each sending to SNS.

#### Scenario: Alarms are created
- **WHEN** ApplicationStack synthesizes
- **THEN** CloudWatch alarms exist for ECS CPU, Aurora ACU, ALB 5xx, and WAF blocked requests

### Requirement: cdk-nag security checks
The system SHALL apply cdk-nag AwsSolutionsChecks to all stacks to validate IAM, S3, and network configurations.

#### Scenario: cdk-nag is applied
- **WHEN** app.py synthesizes
- **THEN** cdk-nag AwsSolutionsChecks Aspect is added to the app

### Requirement: Resource tagging
All resources SHALL be tagged with Project=LibreChat, Environment=<env>, ManagedBy=CDK.

#### Scenario: Tags are applied
- **WHEN** app.py synthesizes
- **THEN** tags for Project, Environment, and ManagedBy are applied to all resources
