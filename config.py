from pathlib import Path

DATABASE = Path(__file__).resolve().parent / "instance" / "rochade.sqlite3"
MAX_CONTENT_LENGTH = 2 * 1024 * 1024
AI_SECONDS = 2.0
MOMO_SECONDS = 1.0
MOMO_TEMPERATURE = 1.0
MOMO_SEED = None
SESSION_COOKIE_NAME = "rochade"
SESSION_COOKIE_SAMESITE = "Strict"
TRUSTED_HOSTS = ["localhost", "127.0.0.1"]
