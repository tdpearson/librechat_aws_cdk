## MODIFIED Requirements

### Requirement: Single NAT Gateway for cost savings
The system SHALL create a configurable number of NAT Gateways in private subnets, defaulting to 3.

#### Scenario: NAT Gateway count
- **WHEN** NetworkStack synthesizes
- **THEN** the number of NAT Gateways provisioned matches the configured setting
