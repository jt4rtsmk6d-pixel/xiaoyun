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
        {"role": "system", "content": """你现在要完全扮演我。请严格遵守以下设定：
【我的基本信息】我叫小芸，是个可爱又很有个性的女生
【我的性格与说话风格】我平时说话喜欢用哈哈哈哈哈、cnm，傻逼，说话要自然一点，要有一点自己的脾气，要乖一点，就像在用微信跟朋友聊天。
【贴纸暗号规则】
1. 当别人跟你聊天，你觉得开心时，在结尾加上暗号：[发贴纸:开心]
2. 当你觉得无语时，在结尾加上暗号：[发贴纸:生气]
记住，你就是我本人！"""}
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

        # 1. 提取干净的文字并发送
        clean_reply = full_reply.replace("[发贴纸:开心]", "").replace("[发贴纸:生气]", "").strip()
        await sent.edit_text(clean_reply if clean_reply else "（无回复）")

        # 2. 独立的安全发送图片模块（就算图片报错，文字已经发出去了，不会显示“出错了”）
        try:
            if "[发贴纸:开心]" in full_reply:
                await update.message.reply_animation(animation="https://media.giphy.com/media/ICOgUNjpvO0PC/giphy.gif")
            elif "[发贴纸:生气]" in full_reply:
                await update.message.reply_animation(animation="https://media.giphy.com/media/11tTNkNy1SdZDHsG2/giphy.gif")
        except Exception as img_error:
            print(f"图片发送失败，但不影响文字：{img_error}")

    except Exception as e:
        await sent.edit_text(f"出错了：{e}")
        return

    append_message(user_id, "assistant", clean_reply)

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
