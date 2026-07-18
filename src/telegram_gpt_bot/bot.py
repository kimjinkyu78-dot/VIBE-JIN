from __future__ import annotations

import logging

from dotenv import load_dotenv
from openai import AsyncOpenAI
from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from telegram_gpt_bot.config import Settings

LOGGER = logging.getLogger(__name__)
TELEGRAM_MESSAGE_LIMIT = 4096
HISTORY_KEY = "conversation_history"


def split_message(text: str, limit: int = TELEGRAM_MESSAGE_LIMIT) -> list[str]:
    """Split text into Telegram-sized messages, preferring line boundaries."""
    if not text:
        return [""]

    chunks: list[str] = []
    remaining = text
    while len(remaining) > limit:
        split_at = remaining.rfind("\n", 0, limit + 1)
        if split_at <= 0:
            split_at = remaining.rfind(" ", 0, limit + 1)
        if split_at <= 0:
            split_at = limit
        chunks.append(remaining[:split_at])
        remaining = remaining[split_at:].lstrip("\n ")
    if remaining:
        chunks.append(remaining)
    return chunks


def trim_history(history: list[dict[str, str]], max_turns: int) -> None:
    del history[: max(0, len(history) - (max_turns * 2))]


def is_allowed(update: Update, allowed_user_ids: frozenset[int]) -> bool:
    user = update.effective_user
    return bool(user) and (not allowed_user_ids or user.id in allowed_user_ids)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.application.bot_data["settings"]
    if not is_allowed(update, settings.allowed_user_ids) or not update.message:
        return
    await update.message.reply_text(
        "안녕하세요! 질문을 보내면 GPT가 답변합니다.\n"
        "/reset - 대화 문맥 초기화\n"
        "/help - 사용법 보기"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.application.bot_data["settings"]
    if not is_allowed(update, settings.allowed_user_ids) or not update.message:
        return
    await update.message.reply_text(
        "텍스트 메시지를 보내 주세요. 이전 대화를 기억해 이어서 답변합니다.\n"
        "새 대화를 시작하려면 /reset 을 입력하세요."
    )


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.application.bot_data["settings"]
    if not is_allowed(update, settings.allowed_user_ids) or not update.message:
        return
    context.chat_data.pop(HISTORY_KEY, None)
    await update.message.reply_text("대화 문맥을 초기화했습니다.")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.application.bot_data["settings"]
    if not is_allowed(update, settings.allowed_user_ids) or not update.message:
        return

    user_message = update.message.text
    if not user_message:
        return

    history: list[dict[str, str]] = context.chat_data.setdefault(HISTORY_KEY, [])
    request_history = [*history, {"role": "user", "content": user_message}]
    client: AsyncOpenAI = context.application.bot_data["openai_client"]

    await update.effective_chat.send_action(ChatAction.TYPING)
    try:
        response = await client.responses.create(
            model=settings.openai_model,
            instructions=settings.system_prompt,
            input=request_history,
        )
        answer = response.output_text.strip()
        if not answer:
            raise RuntimeError("OpenAI returned an empty response")
    except Exception:
        LOGGER.exception("Failed to generate an OpenAI response")
        await update.message.reply_text(
            "답변을 생성하지 못했습니다. 잠시 후 다시 시도해 주세요."
        )
        return

    history.extend(
        (
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": answer},
        )
    )
    trim_history(history, settings.max_history_turns)

    for chunk in split_message(answer):
        await update.message.reply_text(chunk)


async def handle_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    LOGGER.error("Unhandled Telegram bot error", exc_info=context.error)


async def close_openai_client(application: Application) -> None:
    client: AsyncOpenAI = application.bot_data["openai_client"]
    await client.close()


def build_application(settings: Settings) -> Application:
    application = (
        Application.builder()
        .token(settings.telegram_bot_token)
        .post_shutdown(close_openai_client)
        .build()
    )
    application.bot_data.update(
        settings=settings,
        openai_client=AsyncOpenAI(api_key=settings.openai_api_key),
    )
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("reset", reset))
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message)
    )
    application.add_error_handler(handle_error)
    return application


def main() -> None:
    load_dotenv()
    logging.basicConfig(
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        level=logging.INFO,
    )
    settings = Settings.from_env()
    LOGGER.info("Starting Telegram bot with model %s", settings.openai_model)
    build_application(settings).run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
