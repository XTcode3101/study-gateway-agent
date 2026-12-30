"""CẤU HÌNH: nơi duy nhất đọc file .env."""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).parent.parent
load_dotenv(ROOT / ".env")
for output in (sys.stdout, sys.stderr):  # để log tiếng Việt không lỗi trên Windows
    output.reconfigure(encoding="utf-8")


def required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        sys.exit(f"Thiếu {name} trong file .env")
    return value


# Model, theo định dạng OpenAI
LLM_API_KEY = required("LLM_API_KEY")
LLM_BASE_URL = required("LLM_BASE_URL")
LLM_MODEL = required("LLM_MODEL")

# Kênh chat: thiếu token thì kênh đó được bỏ qua
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_USER_ID = os.getenv("TELEGRAM_USER_ID")
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
DISCORD_USER_ID = os.getenv("DISCORD_USER_ID")

# Gateway chỉ mở trên máy này
HOST = "127.0.0.1"
GATEWAY_PORT = 4031
WEB_PORT = 4032

DB_PATH = os.getenv("CHAT_DB") or ROOT / "chat.db"
HISTORY_LIMIT = 40  # số tin gần nhất gửi cho model
