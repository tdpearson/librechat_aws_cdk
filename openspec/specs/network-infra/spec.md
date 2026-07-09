## ADDED Requirements

### Requirement: VPC with 3 AZs and tiered subnets
The system SHALL create a VPC (10.0.0.0/16) with 3 Availability Zones, each containing public subnets (ALB), private subnets with egress (ECS Fargate), and isolated subnets (Aurora).

#### Scenario: VPC is created with correct CIDR
- **WHEN** NetworkStack synthesizes
- **THEN** the VPC has CIDR 10.0.0.0/16 with exactly 3 AZs, 3 public subnets, 3 private subnets, and 3 isolated subnets

### Requirement: Single NAT Gateway for cost savings
The system SHALL create a configurable number of NAT Gateways in private subnets, defaulting to 3.

#### Scenario: NAT Gateway count
- **WHEN** NetworkStack synthesizes
- **THEN** the number of NAT Gateways provisioned matches the configured setting

### Requirement: VPC Endpoints
The system SHALL create S3 Gateway Endpoint and Interface Endpoints for ECR API, ECR DKR, Secrets Manager, CloudWatch Logs, and Bedrock Runtime.

#### Scenario: VPC Endpoints are created
- **WHEN** NetworkStack synthesizes
- **THEN** S3 Gateway Endpoint exists and Interface Endpoints exist for ECR API, ECR DKR, Secrets Manager, CloudWatch Logs, and Bedrock Runtime with Private DNS enabled

### Requirement: S3 uploads bucket with encryption and versioning
The system SHALL create an S3 bucket for file uploads with SSE-S3 encryption, versioning enabled, public access blocked, and lifecycle rules (Glacier at 90d, delete at 365d).

#### Scenario: Uploads bucket is properly configured
- **WHEN** NetworkStack synthesizes
- **THEN** the uploads bucket has encryption=S3_MANAGED, versioning=True, public access blocked, and lifecycle transitions to Glacier at 90 days and deletion at 365 days

### Requirement: S3 logs bucket with lifecycle
The system SHALL create an S3 bucket for ALB access logs with SSE-S3 encryption and deletion lifecycle at 365 days.

#### Scenario: Logs bucket is properly configured
- **WHEN** NetworkStack synthesizes
- **THEN** the logs bucket has SSE-S3 encryption and objects are deleted after 365 days
