from datetime import datetime, timezone

def utc_hour(text):
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc).hour
