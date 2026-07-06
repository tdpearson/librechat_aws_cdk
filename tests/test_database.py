import pytest
from aws_cdk import App
from librechat_cdk.stacks import DatabaseStack
from aws_cdk import aws_ec2 as ec2

def test_database_stack():
    app = App()
    vpc = ec2.Vpc.from_lookup(app, "Vpc", is_default=True)
    db = DatabaseStack(app, "TestDatabaseStack", vpc=vpc)
    assert db.cluster is not None
