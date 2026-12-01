"""Deterministic offline protocol demo; it does not pretend to be model analysis."""

import json


class DemoClient:
    secrets = ()

    def __init__(self):
        self.step = 0

    def complete(self, messages, tools):
        self.step += 1
        if self.step == 1:
            return {"role": "assistant", "content": None, "tool_calls": [{
                "id": "demo_list", "type": "function", "function": {
                    "name": "list_files", "arguments": '{"path":".","limit":20}'}}]}
        envelope = json.loads(messages[-1]["content"])
        if not envelope["ok"]:
            text = "离线演示：列文件失败。未修改文件，未运行测试，未完成代码诊断。"
        else:
            files = envelope["result"]["files"]
            text = ("离线演示已完成工具调用协议验证（不是模型诊断）。\n"
                    f"证据：list_files 返回 {len(files)} 个可访问文件，"
                    f"truncated={envelope['result']['truncated']}。\n"
                    + "\n".join(f"- {path}" for path in files)
                    + "\n未读取代码、修改文件或运行测试。配置 API key 后可执行真实诊断。")
        return {"role": "assistant", "content": text}
