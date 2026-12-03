"""Settings, read from the .env file in the project root."""
import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:  # python-dotenv not installed: use real environment variables only
    pass


def _bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _path(name: str, default: str) -> Path:
    value = Path(os.getenv(name) or default)
    return value if value.is_absolute() else ROOT / value


@dataclass
class Settings:
    # WhatsApp
    chat_name: str = os.getenv("CHAT_NAME", "").strip()
    only_incoming: bool = _bool("ONLY_INCOMING", False)
    process_existing: bool = _bool("PROCESS_EXISTING_MESSAGES", False)
    poll_seconds: float = float(os.getenv("POLL_SECONDS", "3"))
    chrome_profile: Path = _path("CHROME_PROFILE_DIR", "chrome_profile")

    # Storage
    storage: str = os.getenv("STORAGE", "google").strip().lower()  # google | local
    spreadsheet_id: str = os.getenv("SPREADSHEET_ID", "").strip()
    worksheet_name: str = os.getenv("WORKSHEET_NAME", "").strip()
    credentials_file: Path = _path("GOOGLE_CREDENTIALS_FILE", "credentials.json")
    local_csv: Path = _path("LOCAL_CSV_FILE", "data/hr_data.csv")

    # AI (Groq is optional; without a key the bot uses built-in rules)
    groq_api_key: str = os.getenv("GROQ_API_KEY", "").strip()
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()

    # Speech-to-text
    transcriber: str = os.getenv("TRANSCRIBER", "local").strip().lower()  # local | groq
    whisper_model: str = os.getenv("WHISPER_MODEL", "small").strip()
    whisper_task: str = os.getenv("WHISPER_TASK", "auto").strip().lower()  # auto | transcribe | translate
    language: str = os.getenv("SPEECH_LANGUAGE", "ur").strip()

    # Runtime folders
    state_dir: Path = _path("STATE_DIR", "state")
    audio_dir: Path = _path("AUDIO_DIR", "temp_audio")


settings = Settings()
