import json
from unittest.mock import Mock

import pytest
import requests

from src.chat_client import ChatClient, ModelError, ProtocolError, assistant_message
from src.config import Settings
from src.security import sanitize


def response_payload():
    return {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "done"}}]}


def session_for(data=None, status=200):
    session = Mock()
    response = Mock()
    response.status_code = status
    response.iter_content.return_value = [json.dumps(data if data is not None else response_payload()).encode()]
    session.post.return_value.__enter__ = Mock(return_value=response)
    session.post.return_value.__exit__ = Mock(return_value=False)
    return session, response


def test_http_payload_and_single_attempt():
    session, _ = session_for()
    client = ChatClient(Settings(api_key="synthetic-key"), session)
    assert client.complete([{"role": "user", "content": "api_key = synthetic-key"}], [])["content"] == "done"
    session.post.assert_called_once()
    args = session.post.call_args.kwargs
    assert args["allow_redirects"] is False and args["timeout"] == (5, 30)
    assert args["json"]["thinking"] == {"type": "disabled"}
    assert "synthetic-key" not in json.dumps(args["json"])
    assert args["headers"]["Authorization"] == "Bearer synthetic-key"


@pytest.mark.parametrize("status", [301, 401, 429, 500])
def test_http_errors_not_retried(status):
    session, response = session_for(status=status)
    with pytest.raises(ModelError):
        ChatClient(Settings(api_key="fake"), session).complete([], [])
    session.post.assert_called_once()
    response.iter_content.assert_not_called()


def test_timeout_and_large_response():
    session, response = session_for()
    session.post.side_effect = requests.Timeout("synthetic secret")
    with pytest.raises(ModelError, match="不自动重试") as caught:
        ChatClient(Settings(api_key="fake"), session).complete([], [])
    assert "synthetic secret" not in str(caught.value)
    session.post.assert_called_once()
    session, response = session_for()
    response.iter_content.return_value = [b"a" * (256 * 1024 + 1)]
    with pytest.raises(ModelError, match="大小限制"):
        ChatClient(Settings(api_key="fake"), session).complete([], [])


@pytest.mark.parametrize("data", [None, {}, {"choices": []}, {"choices": [None]},
    {"choices": [{"finish_reason": "length", "message": {"role": "assistant", "content": "partial"}}]},
    {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": ""}}]},
    {"choices": [{"finish_reason": "stop", "message": {"role": "user", "content": "bad"}}]},
])
def test_malformed_responses(data):
    with pytest.raises(ProtocolError):
        assistant_message(data)


def test_sanitize_preserves_json_structure():
    original = {"role": "tool", "content": json.dumps({"result": {"content": "api_key = private\nokay"}})}
    safe = sanitize(original)
    content = json.loads(safe["content"])["result"]["content"]
    assert "private" not in content and "okay" in content


def test_falsy_invalid_tool_calls_are_rejected():
    for calls in ({}, False, ""):
        data = response_payload()
        data["choices"][0]["message"]["tool_calls"] = calls
        with pytest.raises(ProtocolError):
            assistant_message(data)


def test_response_time_budget(monkeypatch):
    session, _ = session_for()
    times = iter([0, 31])
    monkeypatch.setattr("src.chat_client.time.monotonic", lambda: next(times))
    with pytest.raises(ModelError, match="时间限制"):
        ChatClient(Settings(api_key="fake"), session).complete([], [])
    session.post.assert_called_once()


@pytest.mark.parametrize("kwargs", [{"api_url": "http://localhost/x"}, {"api_url": "https://user:pass@host/x"}, {"max_rounds": 0}, {"max_tool_calls": True}, {"timeout": 121}])
def test_bad_configuration(kwargs):
    with pytest.raises(ValueError):
        Settings(**kwargs)
