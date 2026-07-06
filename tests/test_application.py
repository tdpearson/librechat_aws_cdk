import pytest
from aws_cdk import App
from librechat_cdk.stacks import ApplicationStack
from aws_cdk import aws_ec2 as ec2

def test_application_stack():
    app = App()
    vpc = ec2.Vpc.from_lookup(app, "Vpc", is_default=True)
    app_stack = ApplicationStack(app, "TestApplicationStack")
    assert app_stack.cluster is not None
