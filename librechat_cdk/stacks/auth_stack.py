from aws_cdk import (
    Stack,
    RemovalPolicy,
    aws_cognito as cognito,
    aws_lambda as _lambda,
    aws_ssm as ssm,
)
from constructs import Construct
from librechat_cdk.config.settings import Settings

class AuthStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Cognito User Pool
        self.user_pool = cognito.UserPool(
            self, "LibreChatUserPool",
            user_pool_name="librechat-user-pool",
            self_sign_up_enabled=False,
            sign_in_aliases=cognito.SignInAliases(
                email=True
            ),
            password_policy=cognito.PasswordPolicy(
                min_length=12,
                require_lowercase=True,
                require_uppercase=True,
                require_digits=True,
                require_symbols=True,
            ),
            removal_policy=RemovalPolicy.RETAIN,
        )

        # Cognito App Client
        self.app_client = self.user_pool.add_client(
            "LibreChatAppClient",
            auth_flows=cognito.AuthFlow(user_password=True),
            generate_secret=True,
            o_auth=cognito.OAuthSettings(
                callback_urls=[f"https://{Settings.DOMAIN_NAME}/oauth/openid/callback"],
                logout_urls=[f"https://{Settings.DOMAIN_NAME}/api/auth/logout"],
                scopes=[
                    cognito.OAuthScope.EMAIL,
                    cognito.OAuthScope.OPENID,
                    cognito.OAuthScope.PROFILE,
                ],
            ),
        )

        # SAML Identity Provider
        self.saml_provider = cognito.CfnUserPoolIdentityProvider(
            self, "SAMLIdentityProvider",
            user_pool_id=self.user_pool.user_pool_id,
            provider_name="SAML-IdP",
            provider_type="SAML",
            provider_details={
                "MetadataURL": Settings.SAML_METADATA_URL,
                "RequestSigningAlgorithm": "RSA_SHA256"
            },
            attribute_mapping={
                "email": "email",
                "given_name": "given_name",
                "family_name": "family_name",
                "custom:saml_groups": "saml_groups",
            },
        )

        # Cognito domain
        self.domain = cognito.UserPoolDomain(
            self, "LibreChatUserPoolDomain",
            user_pool=self.user_pool,
            cognito_domain=cognito.CognitoDomainOptions(
                domain_prefix="librechat-auth"
            )
        )

        # Pre Token Generation Lambda
        self.saml_mapping_lambda = _lambda.Function(
            self, "SamlGroupMappingLambda",
            runtime=_lambda.Runtime.NODEJS_20_X,
            handler="index.handler",
            code=_lambda.Code.from_asset("librechat_cdk/lambda/saml_group_mapping"),
        )

        # Configure Lambda trigger
        self.user_pool.add_trigger(
            cognito.UserPoolOperation.PRE_TOKEN_GENERATION,
            self.saml_mapping_lambda
        )

        # Cognito Groups
        self.users_group = cognito.CfnUserPoolGroup(
            self, "LibreChatUsersGroup",
            user_pool_id=self.user_pool.user_pool_id,
            group_name="librechat-users"
        )
        self.admins_group = cognito.CfnUserPoolGroup(
            self, "LibreChatAdminsGroup",
            user_pool_id=self.user_pool.user_pool_id,
            group_name="librechat-admins"
        )

        # SSM Parameter Store Outputs
        ssm.StringParameter(self, "UserPoolIdParam",
            parameter_name=f"/{self.stack_name}/user-pool-id",
            string_value=self.user_pool.user_pool_id
        )
        ssm.StringParameter(self, "AppClientIdParam",
            parameter_name=f"/{self.stack_name}/app-client-id",
            string_value=self.app_client.user_pool_client_id
        )
        ssm.StringParameter(self, "OidcIssuerUrlParam",
            parameter_name=f"/{self.stack_name}/oidc-issuer",
            string_value=f"https://cognito-idp.{self.region}.amazonaws.com/{self.user_pool.user_pool_id}"
        )
        ssm.StringParameter(self, "ClientSecretArnParam",
            parameter_name=f"/{self.stack_name}/app-client-secret-arn",
            string_value=self.app_client.user_pool_client_secret_arn if hasattr(self.app_client, 'user_pool_client_secret_arn') else "N/A"
        )
