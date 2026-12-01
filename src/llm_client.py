import os
import requests

from src.response_parser import extract_message_text


API_URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-flash"


def request_llm(messages: list[dict]) -> str:


    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise ValueError("Key不存在")


    headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json"
        }

    payload = {
    "model": MODEL,
    "messages": messages,
    "thinking": {"type": "disabled"},
    "stream": False
}


    response = requests.post(
        API_URL,
        headers=headers,
        json=payload,
        timeout=30
 )

    response.raise_for_status()

    data = response.json()

    result = extract_message_text(data)
    return result