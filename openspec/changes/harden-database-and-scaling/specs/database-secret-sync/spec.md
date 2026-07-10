## ADDED Requirements

### Requirement: Database Connection URL Sync
The system SHALL ensure that the `DbUrlSecret` in AWS Secrets Manager is automatically synchronized with the Aurora cluster's endpoint.

#### Scenario: Cluster Endpoint Change
- **WHEN** the Aurora cluster endpoint is modified or recreated
- **THEN** the value of the `/librechat/db/url` secret is updated to the current endpoint URL.
