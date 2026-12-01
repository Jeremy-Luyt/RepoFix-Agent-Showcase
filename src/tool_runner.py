import json

from src.tool_dispatcher import ToolExecutionError, dispatch_tool


def run_tool_step(tool_call: dict, *, dispatcher=None) -> dict:
    """
    执行一次模拟工具调用。
    每次最多调用一个工具，不自动重试。
    """
    tool_call_id = None
    try:
        if not isinstance(tool_call, dict):
            raise ValueError("工具调用必须是字典")

        tool_call_id = tool_call.get("id")
        if not isinstance(tool_call_id, str) or not tool_call_id.strip():
            tool_call_id = None
            raise ValueError("缺少 id 字段或 id 不是字符串")

        if tool_call.get("type") != "function":
            raise ValueError("工具调用 type 必须为 function")

        function = tool_call.get("function")
        if not isinstance(function, dict):
            raise ValueError("缺少 function 字段或 function 不是字典")

        tool_name = function.get("name")
        if not isinstance(tool_name, str) or not tool_name.strip():
            raise ValueError("缺少 name 字段或工具名称不是字符串")

        arguments_text = function.get("arguments")
        if not isinstance(arguments_text, str):
            raise ValueError("缺少 arguments 字段或参数不是 JSON 字符串")

        arguments = json.loads(arguments_text)
        if not isinstance(arguments, dict):
            raise ValueError("工具参数必须是 JSON 对象")
        tool_result = (dispatcher or dispatch_tool)(tool_name, arguments)
    except (ValueError, ToolExecutionError) as exc:
        return {
            "tool_call_id": tool_call_id,
            "ok": False,
            "result": None,
            "error": str(exc),
        }

    return {
        "tool_call_id": tool_call_id,
        "ok": True,
        "result": tool_result,
        "error": None,
    }
