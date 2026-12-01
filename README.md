# RepoFix-Agent

[![tests](https://github.com/Jeremy-Luyt/RepoFix-Agent-Showcase/actions/workflows/tests.yml/badge.svg)](https://github.com/Jeremy-Luyt/RepoFix-Agent-Showcase/actions/workflows/tests.yml)

**有权限边界、有真实调用证据、可复算评价的只读仓库诊断 Agent。**

- 受限工具完成“查看仓库 → 分析 → 证据与修复建议”，不改代码、不执行命令、不自动重试。
- **154 项离线回归测试**；macOS / Linux 与 Python 3.11 / 3.13 的 CI。
- **24 仓库真实对照评测**：Agent 精确定位 18/18，直接 LLM 14/18；两组都识别 18/18 已知问题，也都对 2/6 干净样本误报。工具没有消除模型幻觉，且增加了时延与成本。

| 入口 | 内容 |
| --- | --- |
| [真实评测与全部失败案例](evaluation/benchmark-v1-2026-12-01/README.md) | 双臂指标、用量、成本、逐条报告与局限 |
| [数据与冻结协议](benchmarks/README.md) | 24个样本、标签、oracle、重算与在线复现 |
| [三分钟展示](docs/INTERVIEW_DEMO.md) | 启动、演示、项目取舍与真实结果 |
| [首次真实 API 验证](evaluation/live-smoke-2026-12-01/README.md) | 单例验证与发现的解释错误 |

这里的100%仅是18个合成开发样本的精确标签命中率，不是实际仓库准确率，也不代表整个报告正确。语义评价由实现助手逐条复核，尚无独立人类盲评；完整限制见评测报告。


完整的**只读仓库诊断 Agent**：接收任务，通过受限工具查看仓库，生成包含代码证据、修复建议、验证方法与未验证项的报告。不会修改代码、执行 shell、运行仓库测试或自动重试。

支持 macOS / Linux，Python 3.11+。Windows 原生环境暂不支持；可使用 WSL。

## 快速开始

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'

# 无需 key、无需网络：演示工具调用协议，不冒充模型诊断
repofix-agent --repo ./examples --demo
# 不安装项目时也可以在仓库根目录运行
python -m src --repo ./examples --demo --json
```

## 真实模型诊断

通过环境变量设置 `DEEPSEEK_API_KEY`，不要把密钥写进源码、提交记录或任务文本。示例配置见 `.env.example`；程序不会自动加载 `.env`。

```sh
# 先通过安全方式配置 DEEPSEEK_API_KEY，再运行：
repofix-agent --repo /path/to/repository --online \
  '审查 run_tool_step、dispatch_tool 的异常处理与测试覆盖，给出最小修复建议'

# 机器可读结果
repofix-agent --repo /path/to/repository --online --json \
  --max-rounds 8 --max-tool-calls 24 '定位参数校验后的异常泄漏'
```

`--online` 明确授权本次运行将任务与工具返回的脱敏代码片段发送给配置的模型服务，可能产生 API 费用。`--demo` 与 `--online` 必须且只能指定一个。首次使用建议先运行 demo。

配置项：

| 配置 | 默认值 | 用途 |
| --- | --- | --- |
| `DEEPSEEK_API_KEY` | 无 | 在线模式必须设置，不写入日志 |
| `REPOFIX_MODEL` / `--model` | `deepseek-flash` | 模型名称 |
| `REPOFIX_API_URL` | `https://api.deepseek.com/chat/completions` | 兼容 Chat Completions 的 HTTPS 服务地址 |
| `--max-rounds` | 8 | 模型请求轮数，最多 30 |
| `--max-tool-calls` | 24 | 总工具调用数，最多 60 |

自定义服务地址属于用户配置的信任边界。模型须支持工具调用和 DeepSeek 的 `thinking` 扩展字段。不会跟随 HTTP 重定向；在线客户端不使用环境代理，默认不重试。连接超时 5 秒，读取超时 30 秒，并检查响应读取总时间与 256KB 响应上限。

## 工具与权限

| 工具 | 功能 | 默认限制 |
| --- | --- | --- |
| `list_files` | 递归列出相对文件路径 | 最多 200 个结果 |
| `inspect_file` | 普通文件元数据 | 不读取内容；缺失文件返回 exists=false |
| `read_file` | UTF-8 文本，保留真实行号 | 单文件 128KB，最多 200 行、16000 字符 |
| `search_text` | 字面文本搜索，无正则执行 | 最多 50 条、2MB 文本扫描 |

每次列举/搜索最多检查 1000 个目录条目、12 层目录。达到预算会标记 `truncated`，搜索会报告跳过文件数。目录遍历按文件系统顺序进行，最终列出的选取结果排序；截断结果不代表完整仓库。

所有工具绑定 `--repo` 指定的单个根目录，不修改旧 dispatcher 的全局授权目录。逐级使用目录文件描述符和 `O_NOFOLLOW` 打开路径，拒绝绝对路径、`..`、符号链接、管道和其他特殊文件。凭据文件、`.env*`、`.git`、虚拟环境和构建目录被排除。普通文本中的常见密钥赋值、Bearer、私钥块及配置的 API key 会脱敏；读取/搜索都经过相同过滤，私钥脱敏保留换行数量以保证证据行号。

这些措施是防御层，不能保证识别任意格式或编码的秘密。请只授权适合交给模型分析的仓库。硬链接、仓库根目录被外部替换等情况不等同于操作系统级沙箱；不要同时让不可信进程修改受审仓库。仓库文本作为不可信工具数据回传，不能扩大工具权限；模型仍可能给出错误建议，应用建议前需审阅。

## 调用链与失败协议

```text
CLI → Agent → ChatClient → assistant.tool_calls
                   ↓
             run_tool_step → RepositoryTools.dispatch
                   ↓
      tool 消息（匹配 tool_call_id）→ 模型 → 最终报告
```

工具失败始终回传四字段结果：

```json
{"tool_call_id":"call_1","ok":false,"result":null,"error":"工具执行失败"}
```

Agent 明确处理 `ok=false`；不会把失败结果当成成功数据，也不会重试相同工具参数。模型可以选择不同的读取操作继续收集证据。模型响应整批校验通过后才逐个执行工具；重复 ID、超预算或格式错误不会部分执行该批次。

最终 JSON 含 `ok`、`status`、`summary`、`error`、`model_rounds`、`tool_calls`、`events`。`events` 记录工具名与成功/失败，不保存原始文件内容或参数。最终 `completed` 只表示模型返回了最终文本，不保证所有工具成功或结论正确；需结合 events 和报告中的未验证项判断。

状态包括 `completed`、`budget_exhausted`、`repeated_call`、`model_error`、`configuration_error`。退出码：完成为 0，未完成为 1，CLI 参数错误为 2，中断为 130。`KeyboardInterrupt`、`SystemExit` 不转换为普通工具失败。stdout 只输出报告，程序不主动保存文件；可由用户重定向输出。

## 兼容性与结构

旧 `request_llm(messages)`、`extract_message_text`、`inspect_file`、`dispatch_tool` 接口保留。旧 dispatcher 仍仅允许 `examples/` 元数据检查，原有 85 个测试未重写。新版 Agent 使用独立 `RepositoryTools` 上下文；`run_tool_step` 新增可选关键字参数 `dispatcher`，原调用不变。

```text
src/agent.py             有界工具循环与失败处理
src/chat_client.py       单次 HTTP 调用及协议校验
src/repository_tools.py  仓库工具与路径/资源限制
src/security.py          文本脱敏与 JSON 结构保留
src/config.py            配置与预算验证
src/cli.py               命令行与退出码
src/demo.py              确定性离线演示
tests/                  历史回归与新增边界/端到端测试
```

## 开发验证

```sh
python -m pytest -q
python -m src --repo ./examples --demo --json
```

测试仅使用临时目录、Mock HTTP 和离线 demo，不需要真实 key、不请求模型。另已完成[单个合成样本的真实 DeepSeek 端到端验证](evaluation/live-smoke-2026-12-01/README.md)：定位与证据行号正确，但发现一处解释概括不准确。这不是完整 Benchmark 或总体质量证明。此 Agent 自身没有执行测试的工具；上面的命令由开发者主动运行。

GitHub Actions 提供 macOS / Ubuntu、Python 3.11 / 3.13 的回归测试矩阵，仅授予仓库内容读取权限。本地验证环境为 macOS、Python 3.13；其他矩阵结果以 CI 为准。

工具协议依据：[DeepSeek 官方 Tool Calls](https://api-docs.deepseek.com/guides/tool_calls/) 与 [Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion/)（2026-12-01 查阅）。
