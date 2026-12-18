import os
from dataclasses import dataclass
from dotenv import dotenv_values

_file_settings = dotenv_values(".env")
_file_settings.update(dotenv_values(".env.local"))
for _key, _value in _file_settings.items():
    if _value is not None:
        os.environ.setdefault(_key, _value)

def _enabled(value):
    return value.strip().lower() in {"1", "true", "yes", "on"}

@dataclass
class Settings:
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_model: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip() or "openai/gpt-oss-20b"
    hindsight_api_key: str = os.getenv("HINDSIGHT_API_KEY", "")
    hindsight_base_url: str = os.getenv("HINDSIGHT_BASE_URL", "http://localhost:8888")
    hindsight_bank_id: str = os.getenv("HINDSIGHT_BANK_ID", "dealmind-sales")
    database_path: str = os.getenv("DATABASE_PATH", "data/dealmind.db")
    allow_external_api_calls: bool = _enabled(os.getenv("ALLOW_EXTERNAL_API_CALLS", "false"))

settings = Settings()

