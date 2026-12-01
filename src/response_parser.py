def extract_message_text(response: dict) -> str:

    if "choices" not in response:
        raise ValueError("缺少 choices 字段")

    choices = response["choices"]
    if not isinstance(choices, list) or len(choices)==0:
        raise ValueError("响应结构不符合预期")
    
    choice = choices[0]
    if not isinstance(choice, dict):
        raise ValueError("choice[0]类型错误")

    choice = choices[0]
    if  "message" not in choice:
        raise ValueError("缺少 message 字段")
    
    message = choice["message"]
    if not isinstance(message, dict):
        raise ValueError("message类型错误")
    
    if "content" not in message:
        raise ValueError("缺少 content 字段")
    
    content = message["content"]
    if not isinstance(content, str):
        raise TypeError("content类型错误")
    
    return content