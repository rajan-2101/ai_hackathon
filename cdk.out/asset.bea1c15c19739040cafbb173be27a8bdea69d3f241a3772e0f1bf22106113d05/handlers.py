import json
import boto3
import os
import base64
import uuid
from io import BytesIO
from reportlab.pdfgen import canvas
from botocore.exceptions import ClientError

# Initialize AWS clients
s3_client = boto3.client('s3')
rekognition_client = boto3.client('rekognition')
bedrock_client = boto3.client('bedrock-runtime')
textract_client = boto3.client('textract')
dynamodb = boto3.resource('dynamodb')

BUCKET_NAME = os.environ.get('BUCKET_NAME')
USERS_TABLE = os.environ.get('USERS_TABLE')
REPORTS_TABLE = os.environ.get('REPORTS_TABLE')

def presign_handler(event, context):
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

def face_login_handler(event, context):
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

def gen_questions_handler(event, context):
    """Prompt Bedrock (Claude 3 Haiku) for 3 interview questions."""
    try:
        body = json.loads(event.get('body', '{}'))
        role = body.get('role', 'Software Engineer')
        
        prompt = f"Generate 3 technical interview questions for a {role} position. Return the result as a JSON array of strings."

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

        response = bedrock_client.invoke_model(
            modelId="anthropic.claude-3-haiku-20240307-v1:0",
            body=body_payload
        )
        
        response_body = json.loads(response.get('body').read())
        content_text = response_body['content'][0]['text']
        
        # Attempt to parse JSON from the text response
        try:
             # Find the start and end of the JSON array
            start_index = content_text.find('[')
            end_index = content_text.rfind(']') + 1
            if start_index != -1 and end_index != -1:
                json_str = content_text[start_index:end_index]
                questions = json.loads(json_str)
            else:
                 questions = [content_text] # Fallback if not valid JSON
        except json.JSONDecodeError:
            questions = [content_text]

        return {
            'statusCode': 200,
            'body': json.dumps({'questions': questions})
        }

    except Exception as e:
        print(f"Error generating questions: {e}")
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }

def gen_resume_handler(event, context):
    """Prompt Bedrock for resume content. Use reportlab to draw a PDF. Upload PDF to S3."""
    try:
        body = json.loads(event.get('body', '{}'))
        user_input = body.get('user_input')
        
        if not user_input:
             return {
                'statusCode': 400,
                'body': json.dumps({'error': 'Missing user_input'})
            }

        # 1. Generate Resume Content with Bedrock
        prompt = f"Write a professional resume summary and experience section based on this input: {user_input}. Keep it concise."
        
        body_payload = json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 2000,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        })

        response = bedrock_client.invoke_model(
            modelId="anthropic.claude-3-haiku-20240307-v1:0",
            body=body_payload
        )
        
        response_body = json.loads(response.get('body').read())
        resume_text = response_body['content'][0]['text']

        # 2. Generate PDF with ReportLab
        buffer = BytesIO()
        p = canvas.Canvas(buffer)
        p.drawString(100, 800, "Generated Resume")
        
        # Simple text wrapping/rendering (very basic for demo)
        text_object = p.beginText(100, 780)
        for line in resume_text.split('\n'):
            text_object.textLine(line)
        p.drawText(text_object)
        
        p.showPage()
        p.save()
        buffer.seek(0)

        # 3. Upload PDF to S3
        pdf_key = f"resumes/{uuid.uuid4()}.pdf"
        s3_client.put_object(
            Bucket=BUCKET_NAME,
            Key=pdf_key,
            Body=buffer,
            ContentType='application/pdf'
        )

        # 4. Generate Presigned GET URL
        presigned_url = s3_client.generate_presigned_url(
            'get_object',
            Params={'Bucket': BUCKET_NAME, 'Key': pdf_key},
            ExpiresIn=3600
        )

        return {
            'statusCode': 200,
            'body': json.dumps({'download_url': presigned_url})
        }

    except Exception as e:
        print(f"Error generating resume: {e}")
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }

def verify_doc_handler(event, context):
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

        # Save report to DynamoDB (optional but requested in requirements implicitly by table creation)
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
