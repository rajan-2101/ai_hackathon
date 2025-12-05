import json
import boto3
import os
import uuid
from io import BytesIO
from reportlab.pdfgen import canvas

s3_client = boto3.client('s3')
bedrock_client = boto3.client('bedrock-runtime')
BUCKET_NAME = os.environ.get('BUCKET_NAME')

def handler(event, context):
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
