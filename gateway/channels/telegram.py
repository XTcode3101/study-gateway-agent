"""KÊNH TELEGRAM: gateway tự nối RA, liên tục hỏi "có tin mới không?" (long-polling)."""
import asyncio
import re

import httpx

from gateway import config, session_key
from gateway.channels.common import run_in_background, split_text
from gateway.core import handle_message

API = "https://api.telegram.org"
MAX_LENGTH = 4000  # Telegram cho tối đa 4096
RETRY_SECONDS = 5


async def call(http, method, **params):
    """Gọi một hàm của Telegram Bot API."""
    response = await http.post(f"{API}/bot{config.TELEGRAM_TOKEN}/{method}", json=params)
    data = response.json()
    if not data["ok"]:
        raise RuntimeError(data["description"])
    return data["result"]


async def on_message(http, bot, message):
    chat, sender, text = message["chat"], message.get("from", {}), message.get("text")
    is_private = chat["type"] == "private"
    if not text or sender.get("is_bot"):
        return

    # 1. Có được phép không? Ai cũng tìm ra được bot, nên chỉ phục vụ chủ.
    if str(sender.get("id")) != config.TELEGRAM_USER_ID:
        if is_private:
            await call(http, "sendMessage", chat_id=chat["id"], text=f"Bot riêng. ID của bạn: {sender.get('id')}")
        return

    # 2. Thuộc phiên nào, và trả lời về đâu? Đây là hai câu hỏi khác nhau.
    address = {"chat_id": chat["id"]}
    if is_private:
        session = session_key.MAIN
    else:
        mention = re.compile(rf"@{bot['username']}\b", re.IGNORECASE)
        is_reply = message.get("reply_to_message", {}).get("from", {}).get("id") == bot["id"]
        if not mention.search(text) and not is_reply:
            return  # trong nhóm, chỉ trả lời khi được gọi tên hoặc reply
        topic_id = message["message_thread_id"] if message.get("is_topic_message") else None
        session = session_key.telegram_group(chat["id"], topic_id)
        if topic_id:
            address["message_thread_id"] = topic_id
        text = f"{sender['first_name']}: {mention.sub('', text).strip()}"

    # 3. Đưa vào lõi, rồi gửi câu trả lời về đúng địa chỉ.
    # "Đang gõ" chạy nền: nó chậm hay lỗi cũng không được cản tin vào hàng đợi.
    run_in_background(call(http, "sendChatAction", action="typing", **address))
    try:
        reply = await handle_message(session, text)
        for part in split_text(reply, MAX_LENGTH):
            await call(http, "sendMessage", text=part, **address)
    except Exception as err:
        print(f"[telegram] lỗi khi trả lời: {err!r}")


async def run():
    if not config.TELEGRAM_TOKEN:
        print("[telegram] chưa có TELEGRAM_TOKEN, bỏ qua")
        return
    bot = None
    offset = 0  # nằm ngoài vòng lặp: rớt mạng rồi nối lại vẫn nhớ đã nhận tới đâu
    async with httpx.AsyncClient(timeout=60) as http:
        while True:
            try:
                if bot is None:
                    bot = await call(http, "getMe")
                    print(f"[telegram] đã nối: @{bot['username']}")
                # Telegram giữ request tối đa 30 giây, có tin thì trả về ngay.
                for update in await call(http, "getUpdates", offset=offset, timeout=30):
                    offset = update["update_id"] + 1  # lần hỏi sau sẽ báo Telegram: đã nhận tới đây
                    if "message" in update:
                        run_in_background(on_message(http, bot, update["message"]))
            except Exception as err:  # mất mạng thì chờ rồi hỏi lại
                print(f"[telegram] lỗi: {err!r}, thử lại sau {RETRY_SECONDS} giây")
                await asyncio.sleep(RETRY_SECONDS)
