"""Read local dotenv and Streamlit-injected environment settings safely."""

import ipaddress
import os
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import urlparse

from dotenv import load_dotenv

DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
DEFAULT_HINDSIGHT_BANK_ID = "dealmind-customers"

load_dotenv()


@dataclass(frozen=True)
class Settings:
    groq_api_key: str | None
    groq_model: str
    hindsight_api_key: str | None
    hindsight_base_url: str | None
    hindsight_bank_id: str

    @property
    def groq_configured(self) -> bool:
        return bool(self.groq_api_key)

    @property
    def hindsight_configured(self) -> bool:
        try:
            validate_hindsight_settings(self)
        except ValueError:
            return False
        return True


def get_settings(environ: Mapping[str, str] | None = None) -> Settings:
    """Read settings without ever logging or displaying secret values."""
    values = os.environ if environ is None else environ
    return Settings(
        groq_api_key=values.get("GROQ_API_KEY", "").strip() or None,
        groq_model=values.get("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip()
        or DEFAULT_GROQ_MODEL,
        hindsight_api_key=values.get("HINDSIGHT_API_KEY", "").strip() or None,
        hindsight_base_url=values.get("HINDSIGHT_BASE_URL", "").strip() or None,
        hindsight_bank_id=(
            values.get("HINDSIGHT_BANK_ID", DEFAULT_HINDSIGHT_BANK_ID).strip()
            or DEFAULT_HINDSIGHT_BANK_ID
        ),
    )


def validate_hindsight_settings(settings: Settings) -> tuple[str, str, str]:
    """Return the usable Hindsight URL, key, and bank ID or raise clearly."""
    if not settings.hindsight_api_key:
        raise ValueError("HINDSIGHT_API_KEY is missing from the environment.")
    if not settings.hindsight_base_url:
        raise ValueError("HINDSIGHT_BASE_URL is missing from the environment.")

    try:
        parsed = urlparse(settings.hindsight_base_url)
        hostname = parsed.hostname
        parsed.port
    except ValueError:
        raise ValueError("HINDSIGHT_BASE_URL must be a valid HTTP(S) URL.") from None
    if parsed.scheme not in {"https", "http"} or not parsed.netloc:
        raise ValueError("HINDSIGHT_BASE_URL must be a valid HTTP(S) URL.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("HINDSIGHT_BASE_URL must not contain embedded credentials.")
    if parsed.scheme == "http":
        hostname = (hostname or "").casefold().rstrip(".")
        try:
            is_loopback = ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            is_loopback = hostname == "localhost"
        if not is_loopback:
            raise ValueError("Non-local HINDSIGHT_BASE_URL must use HTTPS.")
    if not settings.hindsight_bank_id:
        raise ValueError("HINDSIGHT_BANK_ID must not be empty.")

    return (
        settings.hindsight_base_url.rstrip("/"),
        settings.hindsight_api_key,
        settings.hindsight_bank_id,
    )
