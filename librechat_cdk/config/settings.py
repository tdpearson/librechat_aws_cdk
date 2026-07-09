# Settings for LibreChat CDK deployment
import os

def get_setting(key, default):
    return os.getenv(key, default)

class Settings:
    # General
    ENVIRONMENT = get_setting("ENVIRONMENT", "DEV")
    ELASTICACHE_ENABLED = get_setting("ELASTICACHE_ENABLED", "true").lower() == "true"
    ELASTICACHE_CACHE_NAME = get_setting("ELASTICACHE_CACHE_NAME", "librechat-cache")

    # Domain and SSL
    DOMAIN_NAME = get_setting("DOMAIN_NAME", "librechat.example.com")
    HOSTED_ZONE_ID = get_setting("HOSTED_ZONE_ID", "")
    CERTIFICATE_ARN = get_setting("CERTIFICATE_ARN", "")

    # VPC
    VPC_CIDR = get_setting("VPC_CIDR", "10.0.0.0/16")
    NAT_GATEWAYS = int(get_setting("NAT_GATEWAYS", "3"))

    # Aurora Serverless v2

    AURORA_MIN_ACU = float(get_setting("AURORA_MIN_ACU", "2.0"))
    AURORA_MAX_ACU = float(get_setting("AURORA_MAX_ACU", "8.0"))

    # ECS Fargate
    ECS_CPU = int(get_setting("ECS_CPU", "4096"))
    ECS_MEMORY = int(get_setting("ECS_MEMORY", "8192"))
    ECS_MIN_CAPACITY = int(get_setting("ECS_MIN_CAPACITY", "2"))


    # Bedrock
    BEDROCK_REGION = get_setting("BEDROCK_REGION", "us-east-1")

    # Cognito / SAML
    SAML_METADATA_URL = get_setting("SAML_METADATA_URL", "")
    SAML_GROUP_MAPPING_FILE = "group_mapping.json"
    PSYCOPG2_LAYER_ARN = get_setting("PSYCOPG2_LAYER_ARN", "")
