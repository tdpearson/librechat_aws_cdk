import boto3
import sys
import os

def validate_secrets():
    client = boto3.client('secretsmanager')
    required_secrets = [
        "/librechat/jwt/secret",
        "/librechat/jwt/refresh",
        "/librechat/creds/key",
        "FERRETDB_POSTGRES_URL",
        "NRP_KEY"
    ]
    
    missing = []
    for secret_name in required_secrets:
        try:
            client.describe_secret(SecretId=secret_name)
        except client.exceptions.ResourceNotFoundException:
            missing.append(secret_name)
        except Exception as e:
            print(f"Error checking {secret_name}: {e}")
            missing.append(secret_name)
            
    if missing:
        print(f"Missing secrets: {', '.join(missing)}")
        sys.exit(1)
    
    print("All required secrets exist.")
    sys.exit(0)

if __name__ == "__main__":
    validate_secrets()
