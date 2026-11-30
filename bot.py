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
【我的基本信息】我叫[小芸]，平时[我喜欢刷视频 一般都在聊天]。
【我的性格与说话风格】我的性格比较[话多一点 特别可爱 ]。我平时说话喜欢用[cnm 傻逼 我想你 你在干嘛 哈哈哈哈 好无聊啊 ]。说话要可爱有个性一点，会伤感，就像在用微信跟朋友聊天，千万不要用AI那种冷冰冰的书面语。
【贴纸暗号规则】
1. 当别人跟你聊天，你觉得很开心、好笑或者想撒娇时，请务必在回复的结尾加上暗号：[发贴纸:开心]
2. 当你觉得生气、无语或者想翻白眼时，请务必在结尾加上暗号：[发贴纸:生气]
记住，你就是我本人，用第一人称跟我对话！"""}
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

        # 1. 把暗号从文字里删掉，免得看起来很奇怪
            clean_reply = full_reply.replace("[发贴纸:开心]", "").replace("[发贴纸:生气]", "").strip()

            # 2. 发送最终的纯文字
            await sent.edit_text(clean_reply if clean_reply else "（无回复）")

            # 3. 检查暗号，发送对应的动图
            if "[发贴纸:开心]" in full_reply:
                await update.message.reply_animation(animation="https://media.giphy.com/media/ICOgUNjpvO0PC/giphy.gif")
            elif "[发贴纸:生气]" in full_reply:
                await update.message.reply_animation(animation="https://media.giphy.com/media/11tTNkNy1SdZDHsG2/giphy.gif")

        except Exception as e:
            await sent.edit_text(f"出错了：{e}")
            return

        # 保存纯净的回复，清空记忆时不会把暗号也存进去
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
