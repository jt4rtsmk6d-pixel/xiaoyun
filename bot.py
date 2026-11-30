import os
import asyncio
from collections import defaultdict
from telegram import Update
from telegram.ext import (
    Application, MessageHandler, filters, ContextTypes, CommandHandler
)
from openai import AsyncOpenAI

# ---------- 配置 ----------
TELEGRAM_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
DEEPSEEK_API_KEY = os.environ["DEEPSEEK_API_KEY"]
DEEPSEEK_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

MAX_HISTORY = 20
user_histories = defaultdict(list)

client = AsyncOpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)

# ---------- 工具函数 ----------
def get_history(user_id: int) -> list:
    return user_histories[user_id][-MAX_HISTORY:]

def append_message(user_id: int, role: str, content: str):
    user_histories[user_id].append({"role": role, "content": content})
    if len(user_histories[user_id]) > MAX_HISTORY:
        user_histories[user_id] = user_histories[user_id][-MAX_HISTORY:]

# ---------- 核心逻辑 ----------
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_text = update.message.text
    if not user_text:
        return

    append_message(user_id, "user", user_text)
    sent = await update.message.reply_text("▌")

    messages = [
        {"role": "system", "content": "你是一个乐于助人的 Telegram 助手，回答简洁清晰。"}
    ] + get_history(user_id)

    full_reply = ""
    try:
        stream = await client.chat.completions.create(
            model="deepseek-chat",
            messages=messages,
            stream=True,
        )
        async for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                full_reply += delta
                if len(full_reply) % 20 < len(delta) or len(full_reply) < 20:
                    try:
                        await sent.edit_text(full_reply + "▌")
                    except Exception:
                        pass

        await sent.edit_text(full_reply if full_reply else "（无回复）")

    except Exception as e:
        await sent.edit_text(f"出错了：{e}")
        return

    append_message(user_id, "assistant", full_reply)

async def reset_history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_histories[user_id] = []
    await update.message.reply_text("对话记忆已清空。")

# ---------- 启动 ----------
def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("reset", reset_history))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.run_polling()

if __name__ == "__main__":
    main()
