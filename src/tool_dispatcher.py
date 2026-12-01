from pathlib import Path
from src.file_inspector import inspect_file


class ToolExecutionError(Exception):
    """底层工具执行失败，对外仅提供安全的固定错误信息。"""


# 位于项目根目录下的 examples/
ALLOWED_ROOT = (
    Path(__file__).resolve().parent.parent / "examples"
).resolve()




tool_schema = {
    "type": "function",
    "function": {
        "name": "inspect_file",
        "description": "获取授权目录内文件的名称、后缀、大小和存在状态，不读取或修改文件内容。",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "相对于授权测试目录的文件路径"
                }
            },
            "required": ["path"],
            "additionalProperties": False
        }
    }
}

def dispatch_tool(tool_name: str, arguments: dict) -> dict:

    # TODO 1：如果 tool_name 不是 "inspect_file"
    # 就抛出 ValueError
    if tool_name != "inspect_file":
        raise ValueError("调用工具名称不符合")
    # TODO 2：暂时返回一个字典，证明名称检查通过
    return {"status": "accepted"}


def dispatch_tool(tool_name: str, arguments: dict) -> dict:

    # 第一关：检查工具名称（你已完成）
    if tool_name != "inspect_file":
        raise ValueError("调用工具名称不符合")

    # 第二关：检查 arguments 是否为字典
    # 已讲解，可自己填入
    if not isinstance(arguments, dict):
        raise ValueError("参数不是字典")
    # 第三关：检查是否存在 "path" 键
    # 已讲解，可自己填入
    if "path" not in arguments:
        raise ValueError("缺少path")
    # 第四关：检查 arguments["path"] 是否是 str
    if not isinstance(arguments["path"], str):
        raise ValueError("路径不是字符串")
    # TODO：你自己完成这一条
    path = Path(arguments["path"])

    if path.is_absolute():
        raise ValueError("不允许使用绝对路径")
    
    target_path = (ALLOWED_ROOT / path).resolve()

    if not target_path.is_relative_to(ALLOWED_ROOT):
        raise ValueError("文件路径超出授权目录")

    if set(arguments) != {"path"}:
        raise ValueError("包含不允许的参数")

    try:
        return inspect_file(target_path)
    except Exception:
        # 仅包围已授权的底层调用；不暴露原始异常或吞掉进程控制信号。
        raise ToolExecutionError("工具执行失败") from None
