# 三分钟项目展示

## 0–45 秒：运行

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m src --repo ./examples --demo --json
```

demo 不需要 key、不请求模型，仅展示真实工具协议与报告结构，不冒充诊断效果。真实使用时在终端安全配置环境变量 DEEPSEEK_API_KEY，然后选择 --online：

```sh
python -m src --repo /path/to/repo --online '审查异常处理和测试覆盖，引用代码证据并给出最小修复建议'
```

## 45–90 秒：解释架构与边界

```mermaid
flowchart LR
    A[CLI: task + explicit repo] --> B[Bounded Agent loop]
    B --> C[DeepSeek Chat Completions]
    C --> D[Validate complete tool-call batch]
    D --> E[Four read-only tools]
    E --> F[Structured result + matching call ID]
    F --> B
    B --> G[Evidence + suggestions + limitations]
```

重点是执行边界：工具白名单、目录描述符与 O_NOFOLLOW、普通文件限制、凭据/构建目录排除、文件与扫描预算、固定安全异常、进程控制异常传播、重复调用阻止。提示词不能授予 shell 或写入能力，因为实现根本没有对应工具。

## 90–150 秒：展示能被复核的评价

打开 [真实评测报告](../evaluation/benchmark-v1-2026-12-01/README.md) 和 case_23 原始结果。

24个小仓库、同一模型、相同代码范围、Agent与直接代码两种入口，一次采样。两组都发现18/18已知问题，但准确行号是18/18对14/18；两组干净样本误报都是2/6。Agent更慢且总用量更高。不能把工具调用成功或JSON解析成功当成诊断正确。

case_23 中模型对正确Decimal代码做了错误推断，是展示评价诚实性的例子。逐finding review和原始usage都公开，可推翻并重算当前评分。

## 150–180 秒：说明取舍和下一步

当前项目是只读诊断，不是自动修复系统。这样可将模型建议与有副作用的执行分开，缩小权限。当前数据简单、同源、样本少，且语义评审非独立盲评；下一步应使用独立多文件仓库、不同难度、重复采样和等预算对照，而不是先宣传整体领先。

离线复核：

```sh
python -m pytest -q
python -m benchmarks.validate
python -m benchmarks.score --run evaluation/benchmark-v1-2026-12-01
```
