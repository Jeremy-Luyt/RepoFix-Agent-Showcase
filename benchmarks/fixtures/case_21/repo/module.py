def parse_flag(value):
    text = value.strip().lower()
    if text not in ("true", "false"):
        raise ValueError("invalid flag")
    return text == "true"
