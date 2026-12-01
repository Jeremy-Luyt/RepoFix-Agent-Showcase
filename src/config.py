from dataclasses import dataclass, field
import os
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Settings:
    api_key: str = field(default="", repr=False)
    model: str = "deepseek-flash"
    api_url: str = "https://api.deepseek.com/chat/completions"
    timeout: int = 30
    max_rounds: int = 8
    max_tool_calls: int = 24
    max_context_chars: int = 100000

    def __post_init__(self):
        parsed = urlsplit(self.api_url)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username
                or parsed.password or parsed.query or parsed.fragment):
            raise ValueError("API 地址必须是不含凭据、查询参数的 HTTPS 地址")
        if not isinstance(self.model, str) or not self.model.strip() or len(self.model) > 100:
            raise ValueError("模型名称不合法")
        for name, low, high in [("timeout", 1, 120), ("max_rounds", 1, 30),
                                ("max_tool_calls", 1, 60), ("max_context_chars", 4000, 200000)]:
            value = getattr(self, name)
            if type(value) is not int or not low <= value <= high:
                raise ValueError("运行预算配置不合法")

    @classmethod
    def from_env(cls, **overrides):
        values = {"api_key": os.environ.get("DEEPSEEK_API_KEY", ""),
                  "model": os.environ.get("REPOFIX_MODEL", "deepseek-flash"),
                  "api_url": os.environ.get("REPOFIX_API_URL", "https://api.deepseek.com/chat/completions")}
        values.update({key: value for key, value in overrides.items() if value is not None})
        return cls(**values)
