import json
import boto3
import os
import uuid

textract_client = boto3.client('textract')
bedrock_client = boto3.client('bedrock-runtime')
dynamodb = boto3.resource('dynamodb')

BUCKET_NAME = os.environ.get('BUCKET_NAME')
REPORTS_TABLE = os.environ.get('REPORTS_TABLE')

def handler(event, context):
    """Use Textract to read doc + Bedrock to compare with claims."""
    try:
        body = json.loads(event.get('body', '{}'))
        doc_key = body.get('doc_key')
        claim = body.get('claim')
        
        if not doc_key or not claim:
             return {
                'statusCode': 400,
                'body': json.dumps({'error': 'Missing doc_key or claim'})
            }

        # 1. Extract text with Textract
        response = textract_client.detect_document_text(
            Document={'S3Object': {'Bucket': BUCKET_NAME, 'Name': doc_key}}
        )
        
        extracted_text = ""
        for item in response['Blocks']:
            if item['BlockType'] == 'LINE':
                extracted_text += item['Text'] + "\n"

        # 2. Verify with Bedrock
        prompt = f"Document Text:\n{extracted_text}\n\nClaim: {claim}\n\nDoes the document support this claim? Answer Yes or No and explain why."
        
        body_payload = json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 1000,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        })

        bedrock_response = bedrock_client.invoke_model(
            modelId="anthropic.claude-3-haiku-20240307-v1:0",
            body=body_payload
        )
        
        response_body = json.loads(bedrock_response.get('body').read())
        verification_result = response_body['content'][0]['text']

        # Save report to DynamoDB
        report_id = str(uuid.uuid4())
        reports_table = dynamodb.Table(REPORTS_TABLE)
        reports_table.put_item(
            Item={
                'report_id': report_id,
                'claim': claim,
                'result': verification_result,
                'doc_key': doc_key
            }
        )

        return {
            'statusCode': 200,
            'body': json.dumps({
                'report_id': report_id,
                'verification_result': verification_result
            })
        }

    except Exception as e:
        print(f"Error verifying document: {e}")
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }
