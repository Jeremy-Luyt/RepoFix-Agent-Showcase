"""Defence in depth for text crossing the model/output boundary."""

import re
import json


def redact(text: str, secrets=()) -> str:
    for secret in secrets:
        if secret:
            text = text.replace(secret, "[REDACTED]")
    text = re.sub(
        r"-----BEGIN [^-\n]*PRIVATE KEY-----[\s\S]*?(?:-----END [^-\n]*PRIVATE KEY-----|\Z)",
        lambda match: "[REDACTED PRIVATE KEY]" + "\n" * match.group(0).count("\n"), text,
    )
    text = re.sub(
        r"(?im)([\"']?(?:[\w-]*(?:api[_-]?key|token|password|passwd|secret)|authorization)"
        r"[\"']?\s*[:=]\s*).+$",
        r"\1[REDACTED]", text,
    )
    text = re.sub(r"(?i)\bBearer\s+[^\s\"']+", "Bearer [REDACTED]", text)
    text = re.sub(r"\b(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9_]{16,}|github_pat_[A-Za-z0-9_]{16,})", "[REDACTED]", text)
    return text


def sanitize(value, secrets=()):
    """Redact string leaves without damaging JSON structure."""
    if isinstance(value, dict):
        return {key: sanitize(item, secrets) for key, item in value.items()}
    if isinstance(value, list):
        return [sanitize(item, secrets) for item in value]
    if isinstance(value, str):
        # Tool arguments and tool-result content may themselves be JSON text.
        try:
            decoded = json.loads(value)
        except (ValueError, RecursionError):
            return redact(value, secrets)
        if isinstance(decoded, (dict, list)):
            return json.dumps(sanitize(decoded, secrets), ensure_ascii=False)
        return redact(value, secrets)
    return value
