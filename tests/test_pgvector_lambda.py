
import importlib
import unittest
from unittest.mock import MagicMock, patch

# Workaround for 'lambda' being a reserved keyword
lambda_module = importlib.import_module('librechat_cdk.lambda.pgvector_setup.index')
handler = lambda_module.handler

class TestPgVectorLambda(unittest.TestCase):
    @patch('psycopg2.connect')
    @patch.dict('os.environ', {'DB_USER': 'testuser', 'DB_PASSWORD': 'testpassword'})
    def test_handler_success(self, mock_connect):
        # Mock psycopg2 connection and cursor
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_conn.cursor.return_value.__enter__.return_value = mock_cur
        mock_connect.return_value = mock_conn

        event = {
            'ResourceProperties': {
                'ClusterEndpoint': 'test-endpoint.aws.com',
                'DBName': 'testdb'
            }
        }
        
        result = handler(event, None)
        
        self.assertEqual(result['status'], 'success')
        mock_connect.assert_called_once_with(
            host='test-endpoint.aws.com',
            database='testdb',
            user='testuser',
            password='testpassword'
        )
        mock_cur.execute.assert_called_once_with("CREATE EXTENSION IF NOT EXISTS vector;")

    @patch('psycopg2.connect')
    @patch.dict('os.environ', {'DB_USER': 'testuser', 'DB_PASSWORD': 'testpassword'})
    def test_handler_failure(self, mock_connect):
        mock_connect.side_effect = Exception("Connection failed")
        
        event = {
            'ResourceProperties': {
                'ClusterEndpoint': 'test-endpoint.aws.com',
                'DBName': 'testdb'
            }
        }
        
        with self.assertRaises(Exception):
            handler(event, None)

if __name__ == '__main__':
    unittest.main()
