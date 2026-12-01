# Reproducible synthetic development evaluation

- `fixtures/`：24 个可单独交给 Agent 的仓库；每个 repo 仅有行为契约与实现。
- `manifest.json`：冻结标签、具体行号、oracle probe 与文件哈希；绝不放入模型工具根目录。
- `build_dataset.py`：可重建数据，更新数据必须递增版本并重新冻结协议，不能用于覆盖既有实验。
- `validate.py`：开发者主动调用，只加载哈希已核对的内置合成源以验证 oracle，不是 Agent 工具或任意仓库执行器。
- `run.py`：显式 `--online` 的真实对照；受请求/token预算限制，不重试。仅跳过已有结果，不补跑失败。
- `score.py`：JSON解析、逐条审查输入、一对一匹配与聚合，不额外调用模型。
- `protocol.md`：付费调用前已冻结并在结果配置中记录 SHA-256。

[真实对照结果](../evaluation/benchmark-v1-2026-12-01/README.md)同时展示准确率、误报、解释错误、费用和限制。
