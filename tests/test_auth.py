import pytest
from aws_cdk import App
from librechat_cdk.stacks import AuthStack

def test_auth_stack():
    app = App()
    auth = AuthStack(app, "TestAuthStack")
    assert auth.user_pool is not None
