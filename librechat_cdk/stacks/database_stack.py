from aws_cdk import (
    Stack,
    Duration,
    CustomResource,
    aws_rds as rds,
    aws_ec2 as ec2,
    aws_secretsmanager as secretsmanager,
    aws_lambda as _lambda,
    aws_iam as iam,
    custom_resources as cr,
    aws_ssm as ssm,
)
import os
from constructs import Construct
from librechat_cdk.config.settings import Settings

class DatabaseStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, vpc: ec2.IVpc, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Aurora Serverless v2 PostgreSQL cluster
        self.cluster = rds.DatabaseCluster(
            self, "LibreChatDBCluster",
            engine=rds.DatabaseClusterEngine.aurora_postgres(
                version=rds.AuroraPostgresEngineVersion.VER_15_4
            ),
            writer=rds.ClusterInstance.serverless_v2("writer", enable_performance_insights=True),
            serverless_v2_min_capacity=Settings.AURORA_MIN_ACU,
            serverless_v2_max_capacity=Settings.AURORA_MAX_ACU,
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_ISOLATED),
            backup=rds.BackupProps(retention=Duration.days(35)),
            deletion_protection=True,
            enable_performance_insights=True,
            default_database_name="postgres",
            parameter_group=rds.ParameterGroup.for_cluster(
                self, "LibreChatDBParamGroup",
                engine=rds.DatabaseClusterEngine.aurora_postgres(
                    version=rds.AuroraPostgresEngineVersion.VER_15_4
                ),
                parameters={
                    "rds.force_ssl": "1",
                },
            ),
        )

        # Database master password secret
        self.db_secret = secretsmanager.Secret(
            self, "DbMasterSecret",
            secret_name="/librechat/db/master",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                require_each_included_type=True,
                exclude_punctuation=True,
            ),
        )
        # Database connection URL secret
        self.db_url_secret = secretsmanager.Secret(
            self, "DbUrlSecret",
            secret_name="/librechat/db/url",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                require_each_included_type=True,
                exclude_punctuation=True,
            ),
        )
        # Note: In a real scenario, we'd link this secret to the cluster, but for now, we'll use it as the source of truth for our connection string

        # Secrets Manager secrets
        self.jwt_secret = secretsmanager.Secret(
            self, "JwtSecret",
            secret_name="/librechat/jwt/secret",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                require_each_included_type=True,
                exclude_punctuation=True,
            ),
        )
        self.jwt_refresh_secret = secretsmanager.Secret(
            self, "JwtRefreshSecret",
            secret_name="/librechat/jwt/refresh",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                require_each_included_type=True,
                exclude_punctuation=True,
            ),
        )
        self.creds_key_secret = secretsmanager.Secret(
            self, "CredsKeySecret",
            secret_name="/librechat/creds/key",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                require_each_included_type=True,
                exclude_punctuation=True,
            ),
        )

        # pgvector Lambda setup
        self.pgvector_lambda = _lambda.Function(
            self, "PgVectorSetupLambda",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="index.handler",
             code=_lambda.Code.from_asset("librechat_cdk/lambda/pgvector_setup"),
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_ISOLATED),
            timeout=Duration.minutes(5),
            layers=[
                _lambda.LayerVersion.from_layer_version_arn(self, "Psycopg2Layer", 
                    Settings.PSYCOPG2_LAYER_ARN)
            ],
        )
        
        # SG rule for port 5432
        self.cluster.connections.allow_from(self.pgvector_lambda, ec2.Port.tcp(5432))

        # Custom Resource to invoke the Lambda
        self.vector_provider = cr.Provider(
            self, "PgVectorProvider",
            on_event_handler=self.pgvector_lambda
        )

        # Secret sync Lambda

        self.secret_sync_lambda = _lambda.Function(
            self, "SecretSyncLambda",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="index.handler",
            code=_lambda.Code.from_asset("librechat_cdk/lambda/secret_sync"),
            timeout=Duration.seconds(30),
        )
        self.db_url_secret.grant_read(self.secret_sync_lambda)

        # Secret sync Custom Resource provider
        self.secret_sync_provider = cr.Provider(
            self, "SecretSyncProvider",
            on_event_handler=self.secret_sync_lambda
        )

        self.vector_extension_resource = CustomResource(
            self, "PgVectorExtensionResource",
            service_token=self.vector_provider.service_token,
            properties={
                "ClusterEndpoint": self.cluster.cluster_endpoint.hostname,
                "DBName": "postgres" # default db
            }
        )

        self.secret_sync_resource = CustomResource(
            self, "DbUrlSyncResource",
            service_token=self.secret_sync_provider.service_token,
            properties={
                "ClusterEndpoint": self.cluster.cluster_endpoint.hostname,
                "SecretName": self.db_url_secret.secret_name
            }
        )


        # SSM Parameter Store Outputs
        ssm.StringParameter(self, "DbEndpointParam",
            parameter_name=f"/{self.stack_name}/db-endpoint",
             string_value=self.cluster.cluster_endpoint.hostname
        )
        ssm.StringParameter(self, "DbPortParam",
            parameter_name=f"/{self.stack_name}/db-port",
            string_value="5432"
        )
        ssm.StringParameter(self, "DbSgIdParam",
            parameter_name=f"/{self.stack_name}/db-sg-id",
            string_value=self.cluster.connections.security_groups[0].security_group_id
        )
