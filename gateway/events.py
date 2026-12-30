"""SỰ KIỆN: lõi báo "đang có chuyện gì", ai quan tâm thì đăng ký nghe.

Nhờ vậy lõi không cần biết có bao nhiêu trang web đang mở, hay web dùng công nghệ gì.
"""
listeners = []


def subscribe(listener):
    listeners.append(listener)


def publish(type, **data):
    for listener in listeners:
        listener({"type": type, **data})
