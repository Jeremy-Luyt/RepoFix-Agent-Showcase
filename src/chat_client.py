"""Single-attempt, non-streaming Chat Completions with bounded response reading."""

import json
import time
import requests

from src.security import sanitize


class ModelError(Exception):
    pass


class ProtocolError(ModelError):
    pass


def assistant_message(data):
    try:
        choice = data["choices"][0]
        message = choice["message"]
        content = message.get("content")
        calls = message.get("tool_calls")
        if calls is None:
            calls = []
        if (choice.get("finish_reason") not in ("stop", "tool_calls")
                or message.get("role") != "assistant"
                or (content is not None and not isinstance(content, str))
                or not isinstance(calls, list) or len(calls) > 8):
            raise ProtocolError("模型响应格式不合法")
        clean = []
        ids = set()
        for call in calls:
            cid, function = call["id"], call["function"]
            if (call.get("type") != "function" or not isinstance(cid, str)
                    or not cid.strip() or len(cid) > 200 or cid in ids
                    or not isinstance(function["name"], str) or not function["name"].strip()
                    or len(function["name"]) > 100
                    or not isinstance(function["arguments"], str)
                    or len(function["arguments"]) > 16000):
                raise ProtocolError("模型工具调用格式不合法")
            ids.add(cid)
            clean.append({"id": cid, "type": "function", "function": {
                "name": function["name"], "arguments": function["arguments"]}})
        if not clean and (not isinstance(content, str) or not content.strip()):
            raise ProtocolError("模型没有返回报告或工具调用")
        result = {"role": "assistant", "content": content}
        if clean:
            result["tool_calls"] = clean
        return result
    except (KeyError, IndexError, TypeError, AttributeError):
        raise ProtocolError("模型响应格式不合法") from None


class ChatClient:
    max_response_bytes = 256 * 1024

    def __init__(self, settings, session=None):
        if not settings.api_key:
            raise ValueError("请设置 DEEPSEEK_API_KEY，或使用 --demo")
        self.settings = settings
        self.secrets = (settings.api_key,)
        self.session = session or requests.Session()
        if session is None:
            self.session.trust_env = False

    def close(self):
        self.session.close()

    def complete(self, messages, tools):
        # Also redact the task and any model-authored text on subsequent rounds.
        safe_messages = sanitize(messages, self.secrets)
        payload = {"model": self.settings.model, "messages": safe_messages, "tools": tools,
                   "thinking": {"type": "disabled"}, "stream": False, "max_tokens": 4096}
        try:
            started = time.monotonic()
            with self.session.post(
                self.settings.api_url,
                headers={"Authorization": f"Bearer {self.settings.api_key}", "Content-Type": "application/json"},
                json=payload, timeout=(5, self.settings.timeout), allow_redirects=False, stream=True,
            ) as response:
                if not 200 <= response.status_code < 300:
                    raise ModelError("模型请求失败，请检查服务状态、配置和账号权限")
                data = bytearray()
                for chunk in response.iter_content(chunk_size=8192):
                    if time.monotonic() - started > self.settings.timeout:
                        raise ModelError("模型响应超过时间限制，不自动重试")
                    data.extend(chunk)
                    if len(data) > self.max_response_bytes:
                        raise ModelError("模型响应超过大小限制")
                return assistant_message(json.loads(data.decode("utf-8")))
        except ModelError:
            raise
        except Exception:
            raise ModelError("模型请求失败，不自动重试") from None
