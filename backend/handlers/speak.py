import json
import boto3
import os
import uuid

polly_client = boto3.client('polly')
s3_client = boto3.client('s3')
BUCKET_NAME = os.environ.get('BUCKET_NAME')

def handler(event, context):
    """Converts text to speech using Polly and returns a presigned URL."""
    try:
        body = json.loads(event.get('body', '{}'))
        text = body.get('text')
        
        if not text:
             return {
                'statusCode': 400,
                'body': json.dumps({'error': 'Missing text'})
            }

        # 1. Synthesize Speech
        response = polly_client.synthesize_speech(
            Text=text,
            OutputFormat='mp3',
            VoiceId='Joanna' # You can change this to Matthew, Ivy, etc.
        )
        
        if 'AudioStream' in response:
            audio_stream = response['AudioStream'].read()
        else:
            raise Exception("No AudioStream found in Polly response")

        # 2. Upload to S3
        audio_key = f"audio/{uuid.uuid4()}.mp3"
        s3_client.put_object(
            Bucket=BUCKET_NAME,
            Key=audio_key,
            Body=audio_stream,
            ContentType='audio/mpeg'
        )

        # 3. Generate Presigned URL
        presigned_url = s3_client.generate_presigned_url(
            'get_object',
            Params={'Bucket': BUCKET_NAME, 'Key': audio_key},
            ExpiresIn=3600
        )

        return {
            'statusCode': 200,
            'body': json.dumps({'audio_url': presigned_url})
        }

    except Exception as e:
        print(f"Error generating speech: {e}")
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }
