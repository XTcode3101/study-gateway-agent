"""LÕI GATEWAY: mọi tin nhắn từ mọi kênh đều đi qua handle_message()."""
import asyncio
from collections import defaultdict

from gateway import agent, events, store

ERROR_REPLY = "⚠️ Lỗi khi gọi model, xem log của gateway."

# Mỗi phiên một khóa: cùng phiên thì xếp hàng, khác phiên thì chạy song song.
locks = defaultdict(asyncio.Lock)


async def handle_message(session: str, text: str) -> str:
    """Nhận một tin của một phiên, trả về câu trả lời hoàn chỉnh."""
    async with locks[session]:
        # 1. Lưu tin của người dùng
        store.save(session, "user", text)
        events.publish("user", session=session, text=text)
        events.publish("sessions", items=store.sessions())

        # 2. Gọi agent kèm lịch sử, có chữ nào báo chữ đó
        reply = ""
        try:
            async for piece in agent.stream(store.history(session)):
                reply += piece
                events.publish("delta", session=session, text=piece)
            if not reply:
                raise RuntimeError("model trả về rỗng")
        except Exception as err:
            print(f"[agent] lỗi: {err!r}")
            reply = ERROR_REPLY  # báo cho người dùng nhưng không lưu vào lịch sử
        else:
            # 3. Lưu câu trả lời
            store.save(session, "assistant", reply)

        events.publish("done", session=session, text=reply)
        return reply
