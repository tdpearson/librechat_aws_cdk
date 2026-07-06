# fixed-vector-init

## Requirements
- The `pgvector` extension must be reliably installed in the Aurora PostgreSQL cluster during deployment.
- The initialization Lambda must be robust to the Custom Resource event structure.

## Specifications
- **Trigger**: `aws_cdk.CustomResource` in the `DatabaseStack`.
- **Lambda Input**: Read `ClusterEndpoint` and `DBName` from the `event` object.
- **Operation**: Connect to the database using the provided endpoint and execute `CREATE EXTENSION IF NOT EXISTS vector;`.
- **Error Handling**: Log connection errors and raise exceptions to ensure the CDK deployment fails if the extension cannot be created.
