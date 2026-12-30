import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DOWNLOAD_DIR = BASE_DIR / "downloads"
DB_PATH = BASE_DIR / "music_bot.db"

DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
MAX_DURATION_SECONDS = 900  # 15 minutes max per track
SEARCH_RESULTS_LIMIT = 8
