from pathlib import Path
import pytest
from src import tool_dispatcher
import json

def test_valid_tool(tmp_path: Path, monkeypatch):

    # 1. 创建授权目录
    allowed_dir = tmp_path / "examples"
    allowed_dir.mkdir()

    # 2. 创建测试文件
    file_path = allowed_dir / "hello.txt"
    file_path.write_text("Hello", encoding="utf-8")

    # 3. 临时设置分发器的授权根目录
    monkeypatch.setattr(
        tool_dispatcher,
        "ALLOWED_ROOT",
        allowed_dir.resolve()
    )

    # 4. 记录调用前的文件内容
    before = file_path.read_bytes()

    # TODO 1：调用 dispatch_tool()
    # 工具名是 "inspect_file"
    # 参数是 {"path": "hello.txt"}
    result = tool_dispatcher.dispatch_tool("inspect_file", {"path": "hello.txt"})
    # TODO 2：断言返回文件名为 hello.txt
    assert result["name"] == "hello.txt"
    # TODO 3：断言文件大小为 5
    assert result["size"] == 5
    # 5. 记录调用后的文件内容
    after = file_path.read_bytes()

    # TODO 4：断言 before 与 after 相等
    assert before == after



def test_unknown_tool():
    # TODO：调用 dispatch_tool
    # 工具名称使用 "delete_file"
    # 使用 pytest.raises(ValueError) 验证拒绝
    with pytest.raises(ValueError):
        tool_dispatcher.dispatch_tool("delete_file", {"path": "hello.txt"})


def test_missing_argument():
    # TODO：调用 dispatch_tool
    # 工具名称使用 "inspect_file"
    # 参数使用空字典 {}
    # 使用 pytest.raises(ValueError) 验证拒绝
    with pytest.raises(ValueError):
        tool_dispatcher.dispatch_tool("inspect_file", {})


def test_path_escape(tmp_path: Path, monkeypatch):
    allowed_dir = tmp_path / "examples"
    allowed_dir.mkdir()

    outside = tmp_path / "outside.txt"
    outside.write_text("SECRET", encoding="utf-8")

    monkeypatch.setattr(
        tool_dispatcher,
        "ALLOWED_ROOT",
        allowed_dir.resolve()
    )

    # TODO：
    # 尝试用 "../outside.txt" 访问外部文件
    # 验证 dispatch_tool 抛出 ValueError
    with pytest.raises(ValueError, match="文件路径超出授权目录"):
        tool_dispatcher.dispatch_tool(
            "inspect_file",
            {"path": "../outside.txt"}
        )


def test_symlink_escape(tmp_path: Path, monkeypatch):
    allowed_dir = tmp_path / "examples"
    allowed_dir.mkdir()

    outside = tmp_path / "outside.txt"
    outside.write_text("SECRET", encoding="utf-8")

    link = allowed_dir / "escape_link"
    link.symlink_to(outside)

    monkeypatch.setattr(
        tool_dispatcher,
        "ALLOWED_ROOT",
        allowed_dir.resolve()
    )

    # TODO：
    # 调用 inspect_file 工具
    # 参数 path 为 "escape_link"
    # 验证抛出 ValueError
    with pytest.raises(ValueError, match="文件路径超出授权目录"):
        tool_dispatcher.dispatch_tool(
            "inspect_file",
            {"path": "escape_link"}
        )

def test_mock_tool_call(tmp_path: Path, monkeypatch):
    allowed_dir = tmp_path / "examples"
    allowed_dir.mkdir()

    file_path = allowed_dir / "hello.txt"
    file_path.write_text("Hello", encoding="utf-8")

    monkeypatch.setattr(
        tool_dispatcher,
        "ALLOWED_ROOT",
        allowed_dir.resolve()
    )

    mock_tool_call = {
        "id": "call_001",
        "type": "function",
        "function": {
            "name": "inspect_file",
            "arguments": '{"path": "hello.txt"}'
        }
    }

    # TODO 1：提取工具名称
    tool_name = mock_tool_call["function"]["name"]

    # TODO 2：json.loads() 解析 arguments
    arguments = json.loads(mock_tool_call["function"]["arguments"])

    # TODO 3：调用 dispatch_tool()
    result = tool_dispatcher.dispatch_tool(tool_name, arguments)

    # 验证返回的信息
    assert result["name"] == "hello.txt"
    assert result["size"] == 5
    assert result["exists"] is True
