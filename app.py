import aws_cdk as cdk
from aws_cdk import App
from librechat_cdk.stacks import NetworkStack, DatabaseStack, AuthStack, ApplicationStack, MonitoringStack

app = App()

# Tags for all resources
cdk.Tags.of(app).add("Project", "LibreChat")
cdk.Tags.of(app).add("Environment", "Production")

# Stack instantiations
network = NetworkStack(app, "LibreChat-Network")
database = DatabaseStack(app, "LibreChat-Database", vpc=network.vpc)
auth = AuthStack(app, "LibreChat-Auth")
application = ApplicationStack(app, "LibreChat-Application", network=network, database=database, auth=auth)
monitoring = MonitoringStack(app, "LibreChat-Monitoring", 
    ecs_cluster=application.cluster, 
    rds_cluster=database.cluster, 
    alb=application.service.load_balancer, 
    waf=application.waf
)

app.synth()
