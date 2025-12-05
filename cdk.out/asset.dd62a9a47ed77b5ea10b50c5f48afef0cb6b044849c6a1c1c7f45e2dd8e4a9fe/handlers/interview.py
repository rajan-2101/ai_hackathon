import json
import boto3
import os

bedrock_client = boto3.client('bedrock-runtime')

def handler(event, context):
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
