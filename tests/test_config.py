import os
import unittest
from unittest.mock import patch

from telegram_gpt_bot.config import Settings


class SettingsTests(unittest.TestCase):
    def test_loads_required_and_default_values(self) -> None:
        with patch.dict(
            os.environ,
            {
                "TELEGRAM_BOT_TOKEN": "telegram-token",
                "OPENAI_API_KEY": "openai-key",
            },
            clear=True,
        ):
            settings = Settings.from_env()

        self.assertEqual(settings.openai_model, "gpt-4.1-mini")
        self.assertEqual(settings.max_history_turns, 10)
        self.assertEqual(settings.allowed_user_ids, frozenset())

    def test_rejects_missing_secrets(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(
                ValueError, "TELEGRAM_BOT_TOKEN, OPENAI_API_KEY"
            ):
                Settings.from_env()

    def test_parses_allowed_user_ids(self) -> None:
        with patch.dict(
            os.environ,
            {
                "TELEGRAM_BOT_TOKEN": "telegram-token",
                "OPENAI_API_KEY": "openai-key",
                "TELEGRAM_ALLOWED_USER_IDS": "123, 456",
            },
            clear=True,
        ):
            settings = Settings.from_env()

        self.assertEqual(settings.allowed_user_ids, frozenset({123, 456}))


if __name__ == "__main__":
    unittest.main()
