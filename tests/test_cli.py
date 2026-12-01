import json
import os
from pathlib import Path
import subprocess
import sys

from src.cli import main


def test_demo_end_to_end_without_network(tmp_path):
    (tmp_path / "app.py").write_text("hello")
    result = subprocess.run([sys.executable, "-m", "src", "--repo", str(tmp_path), "--demo", "--json"],
                            capture_output=True, text=True, timeout=10,
                            env={**os.environ, "DEEPSEEK_API_KEY": "", "PYTHONDONTWRITEBYTECODE": "1"})
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["ok"] and report["tool_calls"] == 1
    assert "不是模型诊断" in report["summary"] and "app.py" in report["summary"]


def test_missing_key_and_bad_root_are_safe(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    assert main(["--repo", str(tmp_path), "--online", "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "configuration_error"
    assert main(["--repo", str(tmp_path / "missing"), "--demo", "--json"]) == 1
    assert "Traceback" not in capsys.readouterr().out
