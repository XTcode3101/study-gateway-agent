"""Chạy: python -m unittest -v   (không cần mạng, khóa model hay token bot)

Mỗi test là một ý của kiến trúc, đọc tên test là hiểu gateway hứa điều gì.
"""
import asyncio
import json
import os
import types
import unittest
from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

# Phải đặt trước khi import gateway, để test không đụng tới .env và chat.db thật.
os.environ.update(
    LLM_API_KEY="test", LLM_BASE_URL="http://127.0.0.1:1", LLM_MODEL="test", CHAT_DB=":memory:",
    TELEGRAM_TOKEN="test", TELEGRAM_USER_ID="7", DISCORD_TOKEN="test", DISCORD_USER_ID="7",
)

import discord
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve

from gateway import core, events, store
from gateway.channels import discord_bot, telegram, web
from gateway.channels.common import split_text


async def fake_agent(history):
    """Model giả: nói lại nó thấy bao nhiêu tin và tin cuối là gì."""
    if history[-1][1] == "hỏng":
        raise RuntimeError("model giả bị lỗi")
    for piece in (f"thấy {len(history)} tin, ", f"cuối: {history[-1][1]}"):
        await asyncio.sleep(0.01)
        yield piece


class GatewayTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        store.db.execute("DELETE FROM messages")
        core.locks.clear()
        self.events = []
        events.subscribe(self.events.append)
        self.addCleanup(events.listeners.pop)
        patcher = patch.object(core.agent, "stream", fake_agent)
        patcher.start()
        self.addCleanup(patcher.stop)

    def order(self):
        return [(e["type"], e["session"]) for e in self.events if e["type"] in ("user", "done")]


class CoreTest(GatewayTest):
    async def test_agent_nhan_duoc_lich_su(self):
        await core.handle_message("a", "một")
        self.assertEqual(await core.handle_message("a", "hai"), "thấy 3 tin, cuối: hai")

    async def test_cung_phien_thi_xep_hang(self):
        await asyncio.gather(core.handle_message("a", "một"), core.handle_message("a", "hai"))
        self.assertEqual(self.order(), [("user", "a"), ("done", "a"), ("user", "a"), ("done", "a")])

    async def test_khac_phien_thi_chay_song_song(self):
        await asyncio.gather(core.handle_message("a", "một"), core.handle_message("b", "hai"))
        self.assertEqual(self.order()[:2], [("user", "a"), ("user", "b")])

    async def test_model_loi_thi_bao_nhung_khong_luu(self):
        self.assertEqual(await core.handle_message("a", "hỏng"), core.ERROR_REPLY)
        self.assertEqual(store.history("a"), [("user", "hỏng")])
        self.assertEqual(await core.handle_message("a", "tiếp"), "thấy 2 tin, cuối: tiếp")

    def test_cat_tin_dai(self):
        self.assertEqual(split_text("abcde", 2), ["ab", "cd", "e"])


class WebTest(GatewayTest):
    async def test_web_noi_vao_gui_tin_va_nhan_chu_dan(self):
        async with serve(web.on_client, "127.0.0.1", 0, origins=web.ORIGINS) as server:
            url = f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}"
            async with connect(url) as ws:
                await ws.send(json.dumps({"type": "chat", "session": "main", "text": "chào"}))
                types_seen = []
                while "done" not in types_seen:
                    types_seen.append(json.loads(await asyncio.wait_for(ws.recv(), 5))["type"])
                self.assertEqual(types_seen, ["user", "sessions", "delta", "delta", "done"])
            with self.assertRaises(Exception):
                await connect(url, origin="https://trang-la.example")


class TelegramTest(GatewayTest):
    async def receive(self, text, sender=7, chat=None, **extra):
        """Giả vờ Telegram vừa đưa tới một tin, trả về các tin bot gửi đi."""
        sent = []

        async def fake_call(http, method, **params):
            if method == "sendChatAction":
                raise RuntimeError("báo đang gõ bị lỗi")  # không được làm rơi tin
            sent.append(params)

        message = {"from": {"id": sender, "first_name": "An"}, "chat": chat or {"id": sender, "type": "private"}, "text": text}
        with patch.object(telegram, "call", fake_call):
            await telegram.on_message(None, {"id": 99, "username": "demo_bot"}, message | extra)
        return sent

    async def test_nhan_rieng_chung_phien_voi_web(self):
        await core.handle_message("main", "tin từ web")
        sent = await self.receive("tin từ telegram")
        self.assertEqual(sent, [{"chat_id": 7, "text": "thấy 3 tin, cuối: tin từ telegram"}])

    async def test_topic_la_phien_rieng_va_tra_ve_dung_topic(self):
        group = {"id": -100, "type": "supergroup"}
        sent = await self.receive("@Demo_Bot chào", chat=group, is_topic_message=True, message_thread_id=42)
        self.assertEqual(sent, [{"chat_id": -100, "message_thread_id": 42, "text": "thấy 1 tin, cuối: An: chào"}])
        self.assertEqual(store.sessions()[0]["session"], "telegram:group:-100:topic:42")

    async def test_rot_mang_roi_noi_lai_thi_khong_xu_ly_trung(self):
        offsets = []

        async def fake_call(http, method, **params):
            if method == "getMe":
                return {"id": 99, "username": "demo_bot"}
            offsets.append(params["offset"])
            if len(offsets) == 1:
                return [{"update_id": 10, "message": {}}]
            if len(offsets) == 2:
                raise RuntimeError("rớt mạng")
            raise asyncio.CancelledError  # đủ rồi, dừng vòng lặp

        with (
            patch.object(telegram, "call", fake_call),
            patch.object(telegram, "on_message", AsyncMock()) as on_message,
            patch.object(telegram, "RETRY_SECONDS", 0),
            self.assertRaises(asyncio.CancelledError),
        ):
            await telegram.run()
        self.assertEqual(offsets, [0, 11, 11])
        self.assertEqual(on_message.call_count, 1)

    async def test_trong_nhom_khong_goi_ten_thi_im_lang(self):
        self.assertEqual(await self.receive("tán gẫu", chat={"id": -100, "type": "group"}), [])
        self.assertEqual(store.sessions(), [])

    async def test_nguoi_la_chi_nhan_lai_id(self):
        sent = await self.receive("chào", sender=8)
        self.assertEqual(sent, [{"chat_id": 8, "text": "Bot riêng. ID của bạn: 8"}])
        self.assertEqual(store.sessions(), [])


class DiscordTest(GatewayTest):
    async def receive(self, text, sender=7, private=False, mention=False):
        me = types.SimpleNamespace(mention="<@99>")
        channel = MagicMock(id=555, send=AsyncMock())
        channel.typing = AsyncMock(side_effect=RuntimeError("báo đang gõ bị lỗi"))
        author = types.SimpleNamespace(id=sender, bot=False, display_name="An")
        message = types.SimpleNamespace(
            author=author, content=text, channel=channel, guild=None if private else object(), mentions=[me] if mention else [],
        )
        with patch.object(discord.Client, "user", new_callable=PropertyMock, return_value=me):
            await discord_bot.on_message(message)
        return [call.args[0] for call in channel.send.call_args_list]

    async def test_chua_noi_duoc_thi_thu_lai(self):
        login = AsyncMock(side_effect=[OSError("mạng chặn"), discord.LoginFailure("token sai")])
        with patch.object(discord_bot.bot.http, "static_login", login), patch.object(discord_bot, "RETRY_SECONDS", 0):
            await discord_bot.run()
        self.assertEqual(login.call_count, 2)

    async def test_nhan_rieng_vao_phien_chinh(self):
        self.assertEqual(await self.receive("chào", private=True), ["thấy 1 tin, cuối: chào"])
        self.assertEqual(store.sessions()[0]["session"], "main")

    async def test_kenh_la_phien_rieng_va_can_goi_ten(self):
        self.assertEqual(await self.receive("tán gẫu"), [])
        self.assertEqual(await self.receive("<@99> chào", mention=True), ["thấy 1 tin, cuối: An: chào"])
        self.assertEqual(store.sessions()[0]["session"], "discord:channel:555")

    async def test_nguoi_la_chi_nhan_lai_id(self):
        self.assertEqual(await self.receive("chào", sender=8, private=True), ["Bot riêng. ID của bạn: 8"])
        self.assertEqual(store.sessions(), [])


if __name__ == "__main__":
    unittest.main()
