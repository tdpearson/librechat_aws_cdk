from aws_cdk import (
    Stack,
    Duration,
    aws_ecs as ecs,
    aws_ecs_patterns as ecs_patterns,
    aws_iam as iam,
    aws_elasticloadbalancingv2 as elbv2,
    aws_ec2 as ec2,
    aws_route53 as route53,
    aws_route53_targets as targets,
    aws_elasticache as elasticache,
    aws_certificatemanager as acm,
    aws_s3 as s3,
    aws_wafv2 as wafv2,
    aws_applicationautoscaling as autoscaling,
    aws_cloudwatch as cloudwatch,
)
from constructs import Construct
from librechat_cdk.config.settings import Settings

class ApplicationStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, network: 'NetworkStack', database: 'DatabaseStack', auth: 'AuthStack', **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # ECS Cluster
        self.cluster = ecs.Cluster(
            self, "LibreChatCluster",
            cluster_name="librechat-cluster",
        )

        # ElastiCache Security Group
        self.cache_security_group = ec2.SecurityGroup(
            self, "LibreChatCacheSG",
            vpc=network.vpc,
            description="Security group for ElastiCache Redis",
            allow_all_outbound=True
        )

        # ElastiCache Serverless Cluster
        self.cache = elasticache.CfnServerlessCache(
            self, "LibreChatCache",
            engine="redis",
            serverless_cache_name=Settings.ELASTICACHE_CACHE_NAME,
            major_engine_version="7",
            security_group_ids=[self.cache_security_group.security_group_id]
        )



        # Task Execution Role (for pulling images, logging)
        self.task_execution_role = iam.Role(
            self, "LibreChatTaskExecutionRole",
            assumed_by=iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AmazonECS_TaskExecutionRole"),
            ],
        )

        # Task Role (for application permissions)
        self.task_role = iam.Role(
            self, "LibreChatTaskRole",
            assumed_by=iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
        )
        
        # Add custom policies
        self.task_role.add_to_policy(iam.PolicyStatement(
            actions=["s3:GetObject", "s3:PutObject", "s3:ListBucket"],
            resources=[
                network.uploads_bucket.bucket_arn,
                network.uploads_bucket.arn_for_objects("*"),
                network.logs_bucket.bucket_arn,
                network.logs_bucket.arn_for_objects("*")
            ]
        ))
        self.task_role.add_to_policy(iam.PolicyStatement(
            actions=["secretsmanager:GetSecretValue"],
            resources=[
                database.jwt_secret.secret_arn,
                database.jwt_refresh_secret.secret_arn,
                database.creds_key_secret.secret_arn,
                database.db_secret.secret_arn,
                database.db_url_secret.secret_arn
            ]
        ))
        self.task_role.add_to_policy(iam.PolicyStatement(
            actions=["bedrock:InvokeModel"],
            resources=[
                f"arn:aws:bedrock:{self.region}::foundation-model/anthropic.claude-3-sonnet-20240229-v1:0",
                f"arn:aws:bedrock:{self.region}::foundation-model/anthropic.claude-3-haiku-20240307-v1:0",
                f"arn:aws:bedrock:{self.region}::foundation-model/amazon.titan-text-express-v1",
            ]
        ))

        # Fargate Task Definition
        self.task_definition = ecs.FargateTaskDefinition(
            self, "LibreChatTaskDef",
            cpu=Settings.ECS_CPU,
            memory_limit_mib=Settings.ECS_MEMORY,
            task_role=self.task_role,
            execution_role=self.task_execution_role,
        )

        # LibreChat Container
        self.librechat_container = self.task_definition.add_container(
            "LibreChat",
            image=ecs.ContainerImage.from_registry("librechat/librechat:v0.1.0"),
            port_mappings=[ecs.PortMapping(container_port=3080)],
            stop_timeout=Duration.seconds(60),
            environment={
                "OIDC_ISSUER": f"https://cognito-idp.{self.region}.amazonaws.com/{auth.user_pool.user_pool_id}",
                "BEDROCK_REGION": Settings.BEDROCK_REGION,
                "REDIS_HOST": self.cache.attr_endpoint_address,
                "MONGO_URI": "mongodb://localhost:27017",
                "S3_BUCKET": network.uploads_bucket.bucket_name,
            },
        )

        # FerretDB Container
        self.ferretdb_container = self.task_definition.add_container(
            "FerretDB",
            image=ecs.ContainerImage.from_registry("ghcr.io/ferretdb/ferretdb:v2.1.0"),
            port_mappings=[ecs.PortMapping(container_port=27017)],
            secrets={
                "FERRETDB_POSTGRES_URL": ecs.Secret.from_secrets_manager(database.db_url_secret),
            },
            environment={},
        )

        # RAG API Container
        self.rag_api_container = self.task_definition.add_container(
            "RAG-API",
            image=ecs.ContainerImage.from_registry("librechat/rag-api:v0.1.0"),
            port_mappings=[ecs.PortMapping(container_port=8000)],
            environment={
                "DB_HOST": database.cluster.cluster_endpoint.hostname,
                "DB_PORT": "5432",
                "POSTGRES_DB": "postgres",
                "POSTGRES_USER": "postgres",
                "PGVECTOR_CREATE_EXTENSION": "False",
            },
        )

        # Container Dependencies
        self.librechat_container.add_container_dependencies(
            ecs.ContainerDependency(container=self.ferretdb_container)
        )

        # Application Load Balanced Fargate Service
        self.service = ecs_patterns.ApplicationLoadBalancedFargateService(
            self, "LibreChatService",
            cluster=self.cluster,
            task_definition=self.task_definition,
            public_load_balancer=True,
            certificate=acm.Certificate.from_certificate_arn(self, "Cert", Settings.CERTIFICATE_ARN),
            redirect_http=True,
            min_healthy_percent=100,
            circuit_breaker=ecs.DeploymentCircuitBreaker(rollback=True),
        )

        # Configure target group attributes
        self.service.target_group.enable_cookie_stickiness(Duration.days(1))
        self.service.target_group.deregulation_delay = Duration.seconds(300)
        self.service.target_group.configure_health_check(
            path="/api/health",
            port="3080"
        )

        # Allow ingress from ECS tasks to ElastiCache
        self.cache_security_group.add_ingress_rule(
            peer=self.service.service.connections.security_groups[0],
            connection=ec2.Port.tcp(6379),
            description="Allow Redis access from ECS tasks"
        )

        # WAF WebACL
        self.waf = wafv2.CfnWebACL(
            self, "LibreChatWebACL",
            scope="REGIONAL",
            visibility_config=wafv2.CfnWebACL.VisibilityConfigProperty(
                cloud_watch_metrics_enabled=True,
                metric_name="LibreChatWebACL",
                sampled_requests_enabled=True
            ),
            default_action=wafv2.CfnWebACL.DefaultActionProperty(
                allow=wafv2.CfnWebACL.AllowActionProperty()
            ),
            rules=[
                wafv2.CfnWebACL.RuleProperty(
                    name="CoreRuleSet",
                    priority=1,
                    action=wafv2.CfnWebACL.RuleActionProperty(allow=wafv2.CfnWebACL.AllowActionProperty()),
                visibility_config=wafv2.CfnWebACL.VisibilityConfigProperty(
                    cloud_watch_metrics_enabled=True,
                    metric_name="CoreRuleSet",
                    sampled_requests_enabled=True
                ),
                    statement=wafv2.CfnWebACL.StatementProperty(
                        managed_rule_group_statement=wafv2.CfnWebACL.ManagedRuleGroupStatementProperty(
                            vendor_name="AWS",
                            name="AWSManagedRulesCommonRuleSet",
                        ),
                    ),
                ),
            ],
        )

        # Route53 A record alias to ALB
        self.dns_record = route53.ARecord(
            self, "LibreChatDnsRecord",
            zone=route53.HostedZone.from_hosted_zone_attributes(
                self, "Zone",
                zone_name=Settings.DOMAIN_NAME,
                hosted_zone_id=Settings.HOSTED_ZONE_ID,
            ),
            target=route53.RecordTarget.from_alias(
                targets.LoadBalancerTarget(self.service.load_balancer)
            ),
        )

        # Auto-scaling
        scaling = self.service.service.auto_scale_task_count(
            min_capacity=Settings.ECS_MIN_CAPACITY,
            max_capacity=10,
        )
        scaling.scale_on_cpu_utilization("CpuScaling",
            target_utilization_percent=70,
        )
        
        # Memory scaling: scale when average memory utilization exceeds 80%
        scaling.scale_on_memory_utilization("MemoryScaling",
            target_utilization_percent=80,
        )



