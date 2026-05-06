import os
from groq import Groq

api_key = os.environ.get('GROQ_API_KEY')
MODEL  = "llama-3.1-8b-instant"

client = Groq(api_key=api_key)

def call_groq(prompt: str, temperature=0) -> str:
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
        max_tokens=1024,
        response_format={"type": "json_object"},
    )
    return response.choices[0].message.content