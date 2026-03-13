import os
import json
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

SYSTEM_PROMPT = """
You are a video game recommendation engine.
You will receive a customer purchase history as JSON.
Respond ONLY with a JSON object (no other text, no markdown):
{
  "recommendations": [{"title": "...", "genre": "...", "reason": "..."}],
  "summary": "brief overall insight"
}
"""

def get_qwen_recommendations(purchase_history_json):
    api_key = os.getenv("DASHSCOPE_API_KEY")
    client = OpenAI(
        api_key=api_key,
        base_url='https://dashscope-intl.aliyuncs.com/compatible-mode/v1'
    )
    
    response = client.chat.completions.create(
        model='qwen-plus',
        messages=[
            {'role': 'system', 'content': SYSTEM_PROMPT},
            {'role': 'user',   'content': json.dumps(purchase_history_json)}
        ]
    )
    
    # Extract the JSON content
    content = response.choices[0].message.content
    # Clean possible markdown formatting if the model ignored "no markdown"
    if content.startswith("```json"):
        content = content.replace("```json", "").replace("```", "").strip()
    elif content.startswith("```"):
        content = content.replace("```", "").strip()
        
    return json.loads(content), response.choices[0].message.content
