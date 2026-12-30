"""Điểm khởi động: bật lõi và mọi kênh chat trong cùng một tiến trình."""
import asyncio

from gateway.channels import discord_bot, telegram, web


async def main():
    # Mỗi kênh có một hàm run() chạy mãi. Thêm kênh mới: viết một file trong channels/ rồi thêm một dòng ở đây.
    await asyncio.gather(
        web.run(),  # ứng dụng tự nối VÀO gateway
        telegram.run(),  # gateway tự nối RA Telegram
        discord_bot.run(),  # gateway tự nối RA Discord
    )


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Đã dừng gateway.")
