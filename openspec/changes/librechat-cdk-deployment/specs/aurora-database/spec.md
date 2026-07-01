## ADDED Requirements

### Requirement: Aurora Serverless v2 PostgreSQL cluster
The system SHALL create an Aurora Serverless v2 PostgreSQL 15.5+ cluster with 2.0–8 ACU scaling, auto-pause disabled, backup retention 35 days, deletion protection enabled, and Performance Insights enabled.

#### Scenario: Aurora cluster is created
- **WHEN** DatabaseStack synthesizes
- **THEN** an Aurora Serverless v2 PostgreSQL cluster exists with min 2.0 ACU, max 8.0 ACU, backup retention 35 days, deletion protection enabled

### Requirement: pgvector extension via Lambda Custom Resource
The system SHALL install the pgvector extension using a Lambda Custom Resource (not AwsCustomResource) running in isolated subnets with `psycopg2` in a Lambda layer.

#### Scenario: pgvector extension is installed
- **WHEN** DatabaseStack deploys
- **THEN** a Lambda runs `CREATE EXTENSION vector;` on the Aurora cluster and returns success to the Custom Resource

### Requirement: Secrets Manager for database credentials
The system SHALL create Secrets Manager secrets for Aurora credentials, JWT_SECRET, JWT_REFRESH_SECRET, and CREDS_KEY.

#### Scenario: Database secrets are created
- **WHEN** DatabaseStack synthesizes
- **THEN** secrets exist at `/librechat/aurora/credentials`, `/librechat/jwt/secret`, `/librechat/jwt/refresh`, and `/librechat/creds/key`

### Requirement: TLS enforcement
The system SHALL enforce TLS on all database connections via parameter group setting `rds.force_ssl=1`.

#### Scenario: SSL is enforced
- **WHEN** DatabaseStack synthesizes
- **THEN** the DB cluster parameter group has `rds.force_ssl=1`
