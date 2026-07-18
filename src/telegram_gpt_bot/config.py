from __future__ import annotations

import os
from dataclasses import dataclass


def _positive_int(name: str, default: int) -> int:
    raw_value = os.getenv(name, str(default))
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if value < 1:
        raise ValueError(f"{name} must be greater than 0")
    return value


def _allowed_user_ids() -> frozenset[int]:
    raw_value = os.getenv("TELEGRAM_ALLOWED_USER_IDS", "").strip()
    if not raw_value:
        return frozenset()

    try:
        return frozenset(int(value.strip()) for value in raw_value.split(","))
    except ValueError as exc:
        raise ValueError(
            "TELEGRAM_ALLOWED_USER_IDS must contain comma-separated integers"
        ) from exc


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    openai_api_key: str
    openai_model: str
    system_prompt: str
    max_history_turns: int
    allowed_user_ids: frozenset[int]

    @classmethod
    def from_env(cls) -> "Settings":
        telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()

        missing = [
            name
            for name, value in (
                ("TELEGRAM_BOT_TOKEN", telegram_bot_token),
                ("OPENAI_API_KEY", openai_api_key),
            )
            if not value
        ]
        if missing:
            raise ValueError(
                f"Missing required environment variable(s): {', '.join(missing)}"
            )

        return cls(
            telegram_bot_token=telegram_bot_token,
            openai_api_key=openai_api_key,
            openai_model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini").strip(),
            system_prompt=os.getenv(
                "SYSTEM_PROMPT",
                "You are a helpful assistant. Reply in the user's language.",
            ).strip(),
            max_history_turns=_positive_int("MAX_HISTORY_TURNS", 10),
            allowed_user_ids=_allowed_user_ids(),
        )
