import unittest

from telegram_gpt_bot.bot import split_message, trim_history


class SplitMessageTests(unittest.TestCase):
    def test_short_message_is_unchanged(self) -> None:
        self.assertEqual(split_message("hello", limit=10), ["hello"])

    def test_prefers_line_boundary(self) -> None:
        self.assertEqual(
            split_message("first line\nsecond line", limit=12),
            ["first line", "second line"],
        )

    def test_splits_long_unbroken_text(self) -> None:
        self.assertEqual(split_message("abcdefghij", limit=4), ["abcd", "efgh", "ij"])


class TrimHistoryTests(unittest.TestCase):
    def test_keeps_requested_number_of_turns(self) -> None:
        history = [
            {"role": role, "content": str(index)}
            for index, role in enumerate(
                ["user", "assistant", "user", "assistant", "user", "assistant"]
            )
        ]

        trim_history(history, max_turns=2)

        self.assertEqual(
            [message["content"] for message in history], ["2", "3", "4", "5"]
        )


if __name__ == "__main__":
    unittest.main()
