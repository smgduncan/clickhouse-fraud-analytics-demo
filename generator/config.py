"""Small local configuration reader; secrets stay in the ignored .env file."""

import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def setting(name: str, default: str = "") -> str:
    if name in os.environ:
        return os.environ[name]
    env_path = ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            key, _, value = line.partition("=")
            if key.strip() == name:
                return value.strip().strip('"').strip("'")
    return default


def client():
    import clickhouse_connect

    password = setting("CLICKHOUSE_PASSWORD")
    if not password:
        raise RuntimeError("Missing CLICKHOUSE_PASSWORD; run scripts/setup.sh")
    return clickhouse_connect.get_client(
        host=setting("CH_HOST", "127.0.0.1"),
        port=int(setting("CH_HTTP_PORT", "18124")),
        username="afg",
        password=password,
        database="afg_fraud",
        connect_timeout=5,
        send_receive_timeout=60,
    )
