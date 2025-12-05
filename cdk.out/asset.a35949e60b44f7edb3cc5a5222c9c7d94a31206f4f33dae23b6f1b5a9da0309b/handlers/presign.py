import json
import boto3
import os
import uuid
from botocore.exceptions import ClientError

s3_client = boto3.client('s3')
BUCKET_NAME = os.environ.get('BUCKET_NAME')

def handler(event, context):
    """Generates S3 Presigned PUT URL for frontend uploads."""
    try:
        # Get filename and file_type from query parameters
        query_params = event.get('queryStringParameters', {})
        file_name = query_params.get('file_name')
        file_type = query_params.get('file_type')
        
        if not file_name:
            return {
                'statusCode': 400,
                'body': json.dumps({'error': 'Missing file_name parameter'})
            }

        # Generate a unique object key
        object_key = f"uploads/{uuid.uuid4()}-{file_name}"

        # Generate the presigned URL
        presigned_url = s3_client.generate_presigned_url(
            'put_object',
            Params={
                'Bucket': BUCKET_NAME,
                'Key': object_key,
                'ContentType': file_type if file_type else 'application/octet-stream'
            },
            ExpiresIn=3600
        )

        return {
            'statusCode': 200,
            'body': json.dumps({
                'upload_url': presigned_url,
                'object_key': object_key
            })
        }
    except Exception as e:
        print(f"Error generating presigned URL: {e}")
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }
