from unittest.mock import Mock

from src.llm_client import request_llm

import requests
import pytest

def test_request_success(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fake-key-for-test")

    fake_response = Mock()

    fake_response.json.return_value = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": "Hello"
                }
            }
        ]
    }

    fake_post = Mock(return_value=fake_response)

    monkeypatch.setattr(
        "src.llm_client.requests.post",
        fake_post
    )

    messages = [
        {"role": "user", "content": "Hi"}
    ]


    result = request_llm(messages)
    assert result == "Hello"
    fake_post.assert_called_once()




def test_request_http_error(monkeypatch):


    monkeypatch.setenv("DEEPSEEK_API_KEY", "fake-key-for-test")

    fake_response = Mock()
    fake_post = Mock(return_value=fake_response)
    fake_response.raise_for_status.side_effect =(
        requests.exceptions.HTTPError("401 Unauthorized")
        )

    monkeypatch.setattr(
        "src.llm_client.requests.post",
        fake_post
    )
    messages = [
        {"role": "user", "content": "Hello"}
    ]


    with pytest.raises(requests.exceptions.HTTPError):
        request_llm(messages)

    fake_response.json.assert_not_called()


def test_request_timeout(monkeypatch):

    monkeypatch.setenv("DEEPSEEK_API_KEY", "fake-key-for-test")

    fake_post = Mock(
    side_effect=requests.exceptions.Timeout("Request timed out")
)

    monkeypatch.setattr(
            "src.llm_client.requests.post",
            fake_post
        )
    messages = [
        {"role": "user", "content": "Hello"}
    ]


    with pytest.raises(requests.exceptions.Timeout):
        request_llm(messages)

    fake_post.assert_called_once()