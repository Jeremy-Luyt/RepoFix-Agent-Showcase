from pathlib import Path
import pytest

from src.file_inspector import inspect_file

def test_normal_file(tmp_path: Path):


    path = tmp_path/"hello.txt"

    path.write_text("Hello", encoding="utf-8")

    dic = inspect_file(path)

    assert dic["size"] == 5
    assert dic["name"] == "hello.txt"
    assert dic["suffix"] == ".txt"
    assert dic["exists"] is True

def test_empty_file(tmp_path: Path):

    path = tmp_path/"empty.txt"

    path.touch()

    result = inspect_file(path)

    assert result["size"] == 0
    assert result["name"] == "empty.txt"
    assert result["suffix"] == ".txt"
    assert result["exists"] is True

def test_missing_file(tmp_path: Path):

    # TODO 1：构造 missing.txt 的路径
    path = tmp_path/"missing.txt"
    # TODO 2：注意！不要创建这个文件

    # TODO 3：调用 inspect_file()
    result = inspect_file(path)
    # TODO 4：检查 name、suffix、size、exists
    assert result["size"] is None
    assert result["name"] == "missing.txt"
    assert result["suffix"] == ".txt"
    assert result["exists"] is False

def test_directory(tmp_path: Path):

    # TODO 1：创建一个名为 sample_dir 的 Path
    path = tmp_path/"sample_dir"
    # TODO 2：使用 mkdir() 真正创建目录
    path.mkdir()
    # TODO 3：使用 pytest.raises(ValueError)
    # 验证 inspect_file() 拒绝目录
    with pytest.raises(ValueError):
        result = inspect_file(path)