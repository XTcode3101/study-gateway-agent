"""KÊNH DISCORD: gateway tự nối RA bằng WebSocket, Discord đẩy tin về khi có."""
import asyncio

import discord

from gateway import config, session_key
from gateway.channels.common import run_in_background, split_text
from gateway.core import handle_message

MAX_LENGTH = 2000
RETRY_SECONDS = 30

# allowed_mentions=none: câu trả lời của model không thể tag @everyone.
bot = discord.Client(intents=discord.Intents.default(), allowed_mentions=discord.AllowedMentions.none())


@bot.event
async def on_ready():
    print(f"[discord] đã nối: {bot.user}")


async def show_typing(channel):
    await channel.typing()


@bot.event
async def on_message(message):
    sender, text = message.author, message.content
    is_private = message.guild is None
    is_mentioned = bot.user in message.mentions
    if not text or sender.bot or not (is_private or is_mentioned):
        return  # trong kênh, chỉ trả lời khi được gọi tên

    # 1. Có được phép không?
    if str(sender.id) != config.DISCORD_USER_ID:
        if is_private:
            await message.channel.send(f"Bot riêng. ID của bạn: {sender.id}")
        return

    # 2. Thuộc phiên nào? Địa chỉ trả lời thì đã có sẵn: message.channel.
    if is_private:
        session = session_key.MAIN
    else:
        session = session_key.discord_channel(message.channel.id)
        text = f"{sender.display_name}: {text.replace(bot.user.mention, '').strip()}"

    # 3. Đưa vào lõi, rồi gửi câu trả lời về đúng địa chỉ.
    run_in_background(show_typing(message.channel))  # chạy nền, không cản tin vào hàng đợi
    try:
        reply = await handle_message(session, text)
        for part in split_text(reply, MAX_LENGTH):
            await message.channel.send(part)
    except Exception as err:
        print(f"[discord] lỗi khi trả lời: {err!r}")


async def run():
    if not config.DISCORD_TOKEN:
        print("[discord] chưa có DISCORD_TOKEN, bỏ qua")
        return
    while True:
        try:
            await bot.start(config.DISCORD_TOKEN)  # đã nối được rồi thì thư viện tự lo việc nối lại
            return
        except discord.LoginFailure:
            print("[discord] DISCORD_TOKEN sai, đã tắt kênh này")
            await bot.close()
            return
        except Exception as err:  # chưa nối được lần đầu: các kênh khác vẫn chạy, kênh này thử lại
            print(f"[discord] lỗi: {err!r}, thử lại sau {RETRY_SECONDS} giây")
            await bot.close()
            bot.clear()
            await asyncio.sleep(RETRY_SECONDS)
