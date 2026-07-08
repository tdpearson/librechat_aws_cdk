import psycopg2
import os

def handler(event, context):
    db_host = event['ResourceProperties'].get('ClusterEndpoint')
    db_name = event['ResourceProperties'].get('DBName', 'postgres')
    db_user = os.environ['DB_USER']
    db_password = os.environ['DB_PASSWORD']
    
    try:
        conn = psycopg2.connect(
            host=db_host,
            database=db_name,
            user=db_user,
            password=db_password
        )
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        conn.close()
        return {"status": "success", "message": "pgvector extension created"}
    except Exception as e:
        print(f"Error: {e}")
        raise e
