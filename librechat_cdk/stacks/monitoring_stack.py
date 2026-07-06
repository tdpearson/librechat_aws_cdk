from aws_cdk import (
    Stack,
    Duration,
    aws_cloudwatch as cloudwatch,
    aws_cloudwatch_actions as cw_actions,
    aws_ecs as ecs,
    aws_rds as rds,
    aws_elasticloadbalancingv2 as elbv2,
    aws_wafv2 as wafv2,
    aws_sns as sns,
)
from constructs import Construct
from librechat_cdk.config.settings import Settings

class MonitoringStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, ecs_cluster, rds_cluster, alb, waf, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # SNS Topic for Alarms
        alarm_topic = sns.Topic(self, "AlarmTopic")

        # Dashboard
        dashboard = cloudwatch.Dashboard(self, "LibreChatDashboard", dashboard_name="LibreChatPerformance")
        
        # Widgets (simplified)
        dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="Aurora ACU",
                left=[rds.DatabaseCluster.metric_serverless_database_capacity(rds_cluster)]
            )
        )

        # Alarms
        # ECS CPU > 80%
        ecs_cpu_metric = ecs.Cluster.metric_cpu_utilization(ecs_cluster)
        ecs_cpu_alarm = cloudwatch.Alarm(self, "EcsCpuAlarm",
            metric=ecs_cpu_metric,
            threshold=80,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
        )
        ecs_cpu_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))

        # Aurora ACU > 6
        aurora_acu_metric = rds.DatabaseCluster.metric_serverless_database_capacity(rds_cluster)
        aurora_acu_alarm = cloudwatch.Alarm(self, "AuroraAcuAlarm",
            metric=aurora_acu_metric,
            threshold=6,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
        )
        aurora_acu_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))

        # ALB 5xx > 10
        alb_5xx_metric = alb.metrics.http_code_elb(
            code=elbv2.HttpCodeElb.ELB_5XX_COUNT
        )
        alb_5xx_alarm = cloudwatch.Alarm(self, "Alb5xxAlarm",
            metric=alb_5xx_metric,
            threshold=10,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
        )
        alb_5xx_alarm.add_alarm_action(cw_actions.SnsAction(alarm_topic))
