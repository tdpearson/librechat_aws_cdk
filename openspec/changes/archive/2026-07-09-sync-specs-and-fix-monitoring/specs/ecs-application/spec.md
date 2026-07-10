## MODIFIED Requirements

### Requirement: ECS Fargate task with sidecar containers
The system SHALL create an ECS Fargate task definition running LibreChat (port 3080), FerretDB (port 27017), and RAG API (port 8000) as sidecar containers, utilizing an external ElastiCache Serverless Redis cluster (port 6379), sharing 4096 CPU / 8192 MB memory.

#### Scenario: Task definition has 3 containers
- **WHEN** ApplicationStack synthesizes
- **THEN** the task definition has 3 container definitions: librechat, ferretdb, and rag_api
