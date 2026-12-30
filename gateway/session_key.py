"""KHÓA PHIÊN: quyết định một tin nhắn thuộc cuộc hội thoại nào.

Hai tin có cùng khóa thì chung lịch sử và chung hàng đợi. Khác khóa thì tách hẳn.
Khóa KHÔNG phải địa chỉ trả lời: địa chỉ do từng kênh tự giữ.
"""

# Web mặc định và tin nhắn riêng ở mọi kênh đều vào đây, nên đổi kênh vẫn tiếp được mạch chuyện.
MAIN = "main"


def telegram_group(chat_id: int, topic_id: int | None = None) -> str:
    key = f"telegram:group:{chat_id}"
    return f"{key}:topic:{topic_id}" if topic_id else key


def discord_channel(channel_id: int) -> str:
    # Thread của Discord cũng có ID riêng như kênh, nên tự thành một phiên riêng.
    return f"discord:channel:{channel_id}"
