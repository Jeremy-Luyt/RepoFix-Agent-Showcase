"""合法参数后的底层异常；不调用网络或真实执行工具。"""

import json
import traceback
from unittest.mock import Mock

import pytest

from src import tool_dispatcher
from src.tool_runner import run_tool_step


FAILURE_MESSAGE = "工具执行失败"
SENSITIVE_MESSAGE = "/private/customer/secret.txt token=synthetic-secret"
RUNTIME_ERRORS = [PermissionError, FileNotFoundError, OSError, RuntimeError, ValueError]


def make_call():
    return {
        "id": "call_runtime",
        "type": "function",
        "function": {
            "name": "inspect_file",
            "arguments": json.dumps({"path": "hello.txt"}),
        },
    }


@pytest.mark.parametrize("error_type", RUNTIME_ERRORS)
def test_runner_structures_backend_failure(error_type, tmp_path, monkeypatch, capsys, caplog):
    monkeypatch.setattr(tool_dispatcher, "ALLOWED_ROOT", tmp_path)
    backend = Mock(side_effect=error_type(SENSITIVE_MESSAGE))
    monkeypatch.setattr(tool_dispatcher, "inspect_file", backend)

    result = run_tool_step(make_call())

    assert result == {
        "tool_call_id": "call_runtime",
        "ok": False,
        "result": None,
        "error": FAILURE_MESSAGE,
    }
    backend.assert_called_once_with(tmp_path / "hello.txt")
    assert SENSITIVE_MESSAGE not in json.dumps(result)
    assert capsys.readouterr() == ("", "")
    assert caplog.text == ""


@pytest.mark.parametrize("error_type", RUNTIME_ERRORS)
def test_dispatcher_sanitizes_backend_failure(error_type, tmp_path, monkeypatch):
    monkeypatch.setattr(tool_dispatcher, "ALLOWED_ROOT", tmp_path)
    backend = Mock(side_effect=error_type(SENSITIVE_MESSAGE))
    monkeypatch.setattr(tool_dispatcher, "inspect_file", backend)

    with pytest.raises(tool_dispatcher.ToolExecutionError) as caught:
        tool_dispatcher.dispatch_tool("inspect_file", {"path": "hello.txt"})

    assert str(caught.value) == FAILURE_MESSAGE
    assert SENSITIVE_MESSAGE not in "".join(traceback.format_exception(caught.value))
    backend.assert_called_once_with(tmp_path / "hello.txt")


@pytest.mark.parametrize("entrypoint", ["runner", "dispatcher"])
@pytest.mark.parametrize("error_type", [KeyboardInterrupt, SystemExit])
def test_process_control_exceptions_propagate(entrypoint, error_type, tmp_path, monkeypatch):
    monkeypatch.setattr(tool_dispatcher, "ALLOWED_ROOT", tmp_path)
    original = error_type("stop")
    backend = Mock(side_effect=original)
    monkeypatch.setattr(tool_dispatcher, "inspect_file", backend)

    with pytest.raises(error_type) as caught:
        if entrypoint == "runner":
            run_tool_step(make_call())
        else:
            tool_dispatcher.dispatch_tool("inspect_file", {"path": "hello.txt"})

    assert caught.value is original
    backend.assert_called_once_with(tmp_path / "hello.txt")


@pytest.mark.parametrize("name,arguments", [
    ("delete_file", {"path": "hello.txt"}),
    ("inspect_file", {}),
    ("inspect_file", {"path": 123}),
    ("inspect_file", {"path": "/private/secret.txt"}),
    ("inspect_file", {"path": "../secret.txt"}),
    ("inspect_file", {"path": "hello.txt", "execute": True}),
])
def test_validation_does_not_enter_backend_boundary(name, arguments, tmp_path, monkeypatch):
    monkeypatch.setattr(tool_dispatcher, "ALLOWED_ROOT", tmp_path)
    backend = Mock(side_effect=RuntimeError(SENSITIVE_MESSAGE))
    monkeypatch.setattr(tool_dispatcher, "inspect_file", backend)

    with pytest.raises(ValueError):
        tool_dispatcher.dispatch_tool(name, arguments)

    backend.assert_not_called()
