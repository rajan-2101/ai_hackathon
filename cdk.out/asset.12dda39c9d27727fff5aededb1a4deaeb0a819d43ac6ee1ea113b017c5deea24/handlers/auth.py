import json
import boto3
import os

rekognition_client = boto3.client('rekognition')
BUCKET_NAME = os.environ.get('BUCKET_NAME')

def handler(event, context):
    """Compares 'source_image' vs 'target_image' in S3 using Rekognition."""
    try:
        body = json.loads(event.get('body', '{}'))
        source_key = body.get('source_key') # Registered user image
        target_key = body.get('target_key') # Login attempt image
        
        if not source_key or not target_key:
             return {
                'statusCode': 400,
                'body': json.dumps({'error': 'Missing source_key or target_key'})
            }

        response = rekognition_client.compare_faces(
            SourceImage={'S3Object': {'Bucket': BUCKET_NAME, 'Name': source_key}},
            TargetImage={'S3Object': {'Bucket': BUCKET_NAME, 'Name': target_key}},
            SimilarityThreshold=80
        )

        if not response['FaceMatches']:
             return {
                'statusCode': 200,
                'body': json.dumps({'match': False, 'similarity': 0})
            }

        similarity = response['FaceMatches'][0]['Similarity']
        
        return {
            'statusCode': 200,
            'body': json.dumps({'match': True, 'similarity': similarity})
        }

    except Exception as e:
        print(f"Error in face login: {e}")
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }
