"""Vài việc nhỏ mà kênh nào cũng cần."""
import asyncio

running = set()  # giữ tham chiếu, nếu không Python có thể dọn mất task đang chạy


def on_finished(task):
    running.discard(task)
    if not task.cancelled() and task.exception():
        print(f"[nền] lỗi: {task.exception()!r}")


def run_in_background(coro):
    """Chạy nền, để kênh vẫn nhận được tin khác trong lúc chờ model trả lời."""
    task = asyncio.create_task(coro)
    running.add(task)
    task.add_done_callback(on_finished)


def split_text(text: str, limit: int) -> list[str]:
    """Cắt câu trả lời dài thành nhiều tin, vì app chat nào cũng giới hạn độ dài."""
    return [text[i : i + limit] for i in range(0, len(text), limit)]
