import argparse
import json
import re
import sys

from src.agent import Agent
from src.chat_client import ChatClient
from src.config import Settings
from src.demo import DemoClient


def parser():
    command = argparse.ArgumentParser(description="RepoFix-Agent：只读仓库诊断，不执行命令或应用补丁")
    command.add_argument("task", nargs="?", default="审查仓库的异常处理与测试覆盖，给出有证据的修复建议")
    command.add_argument("--repo", required=True, help="明确授权分析的仓库目录")
    command.add_argument("--demo", action="store_true", help="离线协议演示；不发起模型请求")
    command.add_argument("--online", action="store_true", help="允许将任务和脱敏工具结果发送到配置的模型服务")
    command.add_argument("--json", action="store_true", dest="json_output", help="输出结构化结果")
    command.add_argument("--model", help="覆盖 REPOFIX_MODEL")
    command.add_argument("--max-rounds", type=int)
    command.add_argument("--max-tool-calls", type=int)
    return command


def main(argv=None):
    command = parser()
    args = command.parse_args(argv)
    if args.demo == args.online:
        command.error("必须且只能指定 --demo 或 --online")
    client = None
    try:
        settings = Settings.from_env(model=args.model, max_rounds=args.max_rounds, max_tool_calls=args.max_tool_calls)
        # Validate repository before constructing a network client.
        if args.demo:
            client = DemoClient()
        else:
            client = ChatClient(settings)
        result = Agent(args.repo, client, settings).run(args.task)
    except KeyboardInterrupt:
        print("已中断。", file=sys.stderr)
        return 130
    except Exception:
        result = {"ok": False, "status": "configuration_error", "summary": "请检查仓库目录、运行参数和 API 配置；不会自动重试。",
                  "error": "configuration_error", "model_rounds": 0, "tool_calls": 0, "events": []}
    finally:
        if isinstance(client, ChatClient):
            client.close()
    if args.json_output:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", result["summary"]))
        print(f"\n状态：{result['status']}；模型轮数：{result['model_rounds']}；工具调用：{result['tool_calls']}")
    return 0 if result["ok"] else 1
