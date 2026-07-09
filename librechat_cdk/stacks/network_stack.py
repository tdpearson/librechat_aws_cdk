from aws_cdk import (
    Stack,
    RemovalPolicy,
    aws_ec2 as ec2,
    aws_s3 as s3,
    aws_ssm as ssm,
    Duration,
)
from constructs import Construct
from librechat_cdk.config.settings import Settings

class NetworkStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # VPC Setup
        self.vpc = ec2.Vpc(
            self, "LibreChatVPC",
            ip_addresses=ec2.IpAddresses.cidr(Settings.VPC_CIDR),
             max_azs=3,
             nat_gateways=Settings.NAT_GATEWAYS,
             subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Public",
                    subnet_type=ec2.SubnetType.PUBLIC,
                    cidr_mask=24
                ),
                ec2.SubnetConfiguration(
                    name="Private",
                    subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS,
                    cidr_mask=24
                ),
                ec2.SubnetConfiguration(
                    name="Isolated",
                    subnet_type=ec2.SubnetType.PRIVATE_ISOLATED,
                    cidr_mask=24
                ),
            ]
        )

        # VPC Endpoints
        # S3 Gateway endpoint
        self.vpc.add_gateway_endpoint("S3Gateway",
            service=ec2.GatewayVpcEndpointAwsService.S3
        )

        # Interface Endpoints
        self.vpc.add_interface_endpoint("ECRAPI",
            service=ec2.InterfaceVpcEndpointAwsService.ECR
        )
        self.vpc.add_interface_endpoint("ECRDKR",
            service=ec2.InterfaceVpcEndpointAwsService.ECR_DOCKER
        )
        self.vpc.add_interface_endpoint("SecretsManager",
            service=ec2.InterfaceVpcEndpointAwsService.SECRETS_MANAGER
        )
        self.vpc.add_interface_endpoint("CloudWatchLogs",
            service=ec2.InterfaceVpcEndpointAwsService.CLOUDWATCH_LOGS
        )
        self.vpc.add_interface_endpoint("BedrockRuntime",
            service=ec2.InterfaceVpcEndpointAwsService.BEDROCK_RUNTIME
        )

        # S3 Uploads Bucket
        self.uploads_bucket = s3.Bucket(
            self, "LibreChatUploadsBucket",
            versioned=True,
            encryption=s3.BucketEncryption.S3_MANAGED,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            lifecycle_rules=[
                s3.LifecycleRule(
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.GLACIER,
                            transition_after=Duration.days(90),
                        ),
                    ],
                    expiration=Duration.days(365),
                ),
            ],
        )

        # S3 Logs Bucket
        self.logs_bucket = s3.Bucket(
            self, "LibreChatLogsBucket",
            encryption=s3.BucketEncryption.S3_MANAGED,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            lifecycle_rules=[
                s3.LifecycleRule(
                    expiration=Duration.days(365),
                ),
            ],
            removal_policy=RemovalPolicy.RETAIN if Settings.ENVIRONMENT == "PROD" else RemovalPolicy.DESTROY # RETAIN in prod, DESTROY in dev
        )

        # SSM Parameter Store Outputs
        ssm.StringParameter(self, "VpcIdParam",
            parameter_name=f"/{self.stack_name}/vpc-id",
            string_value=self.vpc.vpc_id
        )
        ssm.StringParameter(self, "PrivateSubnetsParam",
            parameter_name=f"/{self.stack_name}/private-subnets",
            string_value=",".join([s.subnet_id for s in self.vpc.private_subnets])
        )
        ssm.StringParameter(self, "IsolatedSubnetsParam",
            parameter_name=f"/{self.stack_name}/isolated-subnets",
            string_value=",".join([s.subnet_id for s in self.vpc.isolated_subnets])
        )
        ssm.StringParameter(self, "UploadsBucketNameParam",
            parameter_name=f"/{self.stack_name}/uploads-bucket",
            string_value=self.uploads_bucket.bucket_name
        )
        ssm.StringParameter(self, "LogsBucketNameParam",
            parameter_name=f"/{self.stack_name}/logs-bucket",
            string_value=self.logs_bucket.bucket_name
        )
