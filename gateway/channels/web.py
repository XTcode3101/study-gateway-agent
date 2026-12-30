"""KÊNH WEB: ứng dụng tự nối VÀO gateway qua WebSocket.

Ứng dụng gửi lên:   {"type": "sessions"}
                    {"type": "history", "session": "..."}
                    {"type": "chat", "session": "...", "text": "..."}
Gateway gửi xuống:  sessions, history            (trả lời câu hỏi ở trên)
                    user, delta, done, sessions  (sự kiện của mọi phiên, kể cả tin từ Telegram/Discord)
"""
import asyncio
import json

from websockets.asyncio.server import broadcast, serve

from gateway import config, events, store
from gateway.channels.common import run_in_background
from gateway.core import handle_message

clients = set()

# Chỉ trang web của demo được nối vào, trang lạ mở trong trình duyệt thì không.
# None là cho script chạy trên máy, vì script không gửi Origin.
ORIGINS = [f"http://127.0.0.1:{config.WEB_PORT}", f"http://localhost:{config.WEB_PORT}", None]


def forward_event(event):
    broadcast(clients, json.dumps(event))


events.subscribe(forward_event)


async def on_client(ws):
    clients.add(ws)
    try:
        async for raw in ws:
            message = json.loads(raw)
            if message["type"] == "sessions":
                await ws.send(json.dumps({"type": "sessions", "items": store.sessions()}))
            elif message["type"] == "history":
                session = message["session"]
                await ws.send(json.dumps({"type": "history", "session": session, "items": store.history(session)}))
            elif message["type"] == "chat":
                # Không cần gửi trả ở đây: câu trả lời tới web qua sự kiện.
                run_in_background(handle_message(message["session"], message["text"]))
    finally:
        clients.discard(ws)


async def run():
    async with serve(on_client, config.HOST, config.GATEWAY_PORT, origins=ORIGINS):
        print(f"[web] chờ ứng dụng nối vào ws://{config.HOST}:{config.GATEWAY_PORT}")
        await asyncio.Future()  # chạy mãi
