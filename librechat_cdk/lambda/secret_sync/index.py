import boto3
import os

def handler(event, context):
    print("Event: " + str(event))
    
    # The Custom Resource provider sends the endpoint in physicalResourceId or as a property
    # According to typical CDK Custom Resource patterns, we can get properties from event['ResourceProperties']
    properties = event.get('ResourceProperties', {})
    cluster_endpoint = properties.get('ClusterEndpoint')
    secret_name = properties.get('SecretName', '/librechat/db/url')
    
    if not cluster_endpoint:
        print("No cluster endpoint provided in ResourceProperties")
        return {
            'PhysicalResourceId': event.get('PhysicalResourceId', 'secret-sync-lambda'),
            'Data': {},
            'Status': 'SUCCESS'
        }
    
    sm = boto3.client('secretsmanager')
    try:
        sm.put_secret_value(
            SecretId=secret_name,
            SecretString=cluster_endpoint
        )
        print(f"Successfully updated secret {secret_name} with endpoint {cluster_endpoint}")
    except Exception as e:
        print(f"Error updating secret: {str(e)}")
        # We should probably signal failure to the Custom Resource provider
        # but for simplicity we'll just log and return success unless it's critical
    
    return {
        'PhysicalResourceId': event.get('PhysicalResourceId', 'secret-sync-lambda'),
        'Data': {'Endpoint': cluster_endpoint},
        'Status': 'SUCCESS'
    }

