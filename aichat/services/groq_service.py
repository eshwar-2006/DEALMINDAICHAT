import logging

from groq import Groq
from config.settings import settings

logger = logging.getLogger("dealmind.groq")

class GroqService:
    def __init__(self):
        self.api_key = settings.groq_api_key.strip()
        self.model = settings.groq_model
        self.client = (
            Groq(api_key=self.api_key, timeout=30.0, max_retries=1)
            if settings.allow_external_api_calls and self.api_key
            else None
        )

    @property
    def enabled(self):
        return self.client is not None and settings.allow_external_api_calls

    def chat(self, system_prompt, user_prompt, temperature=0.5, max_tokens=700):
        if not settings.allow_external_api_calls:
            return None, "External API calls are disabled. Enable them after replacing exposed credentials."
        if not self.enabled:
            return None, "Groq is not configured. Add GROQ_API_KEY to .env."
        if not self.model:
            return None, "GROQ_MODEL is empty. Configure a model before making a request."
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            content = response.choices[0].message.content
            if not isinstance(content, str) or not content.strip():
                return None, "Groq returned an empty response."
            return content, None
        except Exception as exc:
            status_code = getattr(exc, "status_code", None)
            logger.warning("Groq request failed (%s, status=%s)", type(exc).__name__, status_code)
            if status_code == 401:
                return None, "Groq rejected the configured credentials."
            if status_code == 404:
                return None, "Groq could not find or authorize the configured model."
            if status_code == 429:
                return None, "Groq rate limit reached. Try again later."
            if "timeout" in type(exc).__name__.lower():
                return None, "Groq request timed out. Try again later."
            return None, "Groq request failed. Check service availability and configuration."

