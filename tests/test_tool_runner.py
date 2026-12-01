from unittest.mock import Mock

import pytest

from src import tool_dispatcher, tool_runner
from src.tool_runner import run_tool_step


def make_call(name="inspect_file", arguments='{"path": "hello.txt"}'):
    return {
        "id": "call_002",
        "type": "function",
        "function": {"name": name, "arguments": arguments},
    }


def test_success(tmp_path, monkeypatch):
    monkeypatch.setattr(tool_dispatcher, "ALLOWED_ROOT", tmp_path)
    path = tmp_path / "hello.txt"
    path.write_text("Hello", encoding="utf-8")

    result = run_tool_step(make_call())

    assert result == {
        "tool_call_id": "call_002",
        "ok": True,
        "result": {"name": "hello.txt", "suffix": ".txt", "size": 5, "exists": True},
        "error": None,
    }
    assert path.read_text(encoding="utf-8") == "Hello"


@pytest.mark.parametrize("call", [
    make_call(name="delete_file"),
    make_call(arguments='{"path": "hello.txt"'),
    make_call(arguments="[]"),
    make_call(arguments='{"path": 123}'),
    make_call(arguments={"path": "hello.txt"}),
    make_call(name=None),
    {"id": "call_002"},
    {"id": "call_002", "function": {}},
    {"id": "call_002", "function": []},
    {},
    None,
])
def test_failure(call):
    result = run_tool_step(call)

    assert result["tool_call_id"] == (call.get("id") if isinstance(call, dict) else None)
    assert result["ok"] is False
    assert result["result"] is None
    assert isinstance(result["error"], str)
    assert result["error"]


@pytest.mark.parametrize("call", [None, [], "invalid", 123])
def test_non_dictionary_request(call, monkeypatch):
    dispatcher = Mock()
    monkeypatch.setattr(tool_runner, "dispatch_tool", dispatcher)

    result = run_tool_step(call)

    assert result == {
        "tool_call_id": None,
        "ok": False,
        "result": None,
        "error": "工具调用必须是字典",
    }
    dispatcher.assert_not_called()


@pytest.mark.parametrize("field,value", [
    ("id", None), ("id", 123), ("id", ""), ("id", "  "),
    ("type", None), ("type", "other"), ("type", []),
    ("function", None), ("function", []), ("function", "invalid"),
])
def test_invalid_top_level_field(field, value, monkeypatch):
    call = make_call()
    call[field] = value
    assert_rejected_without_dispatch(call, monkeypatch)


@pytest.mark.parametrize("field", ["id", "type", "function"])
def test_missing_top_level_field(field, monkeypatch):
    call = make_call()
    del call[field]
    assert_rejected_without_dispatch(call, monkeypatch)


@pytest.mark.parametrize("field,value", [
    ("name", None), ("name", 123), ("name", ""), ("name", "  "),
    ("arguments", None), ("arguments", 123), ("arguments", {}),
    ("arguments", []), ("arguments", b"{}"),
    ("arguments", ""), ("arguments", '{"path": "hello.txt"'),
    ("arguments", "[]"), ("arguments", "null"),
    ("arguments", "123"), ("arguments", '"hello"'),
])
def test_invalid_function_field(field, value, monkeypatch):
    call = make_call()
    call["function"][field] = value
    assert_rejected_without_dispatch(call, monkeypatch)


@pytest.mark.parametrize("field", ["name", "arguments"])
def test_missing_function_field(field, monkeypatch):
    call = make_call()
    del call["function"][field]
    assert_rejected_without_dispatch(call, monkeypatch)


def assert_rejected_without_dispatch(call, monkeypatch):
    dispatcher = Mock()
    monkeypatch.setattr(tool_runner, "dispatch_tool", dispatcher)

    result = run_tool_step(call)

    expected_id = call.get("id")
    if not isinstance(expected_id, str) or not expected_id.strip():
        expected_id = None
    assert result["tool_call_id"] == expected_id
    assert result["ok"] is False
    assert result["result"] is None
    assert isinstance(result["error"], str)
    assert result["error"]
    dispatcher.assert_not_called()
