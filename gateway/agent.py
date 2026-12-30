"""AGENT: nhận lịch sử, trả chữ dần. Không biết tin đến từ kênh nào.

Muốn đổi sang agent khác (có tool, LangGraph, Pi...) thì chỉ cần giữ nguyên hàm stream().
"""
from langchain_openai import ChatOpenAI

from gateway import config

SYSTEM_PROMPT = "Bạn là trợ lý hữu ích, trả lời ngắn gọn, không dùng Markdown."

model = ChatOpenAI(
    api_key=config.LLM_API_KEY,
    base_url=config.LLM_BASE_URL,
    model=config.LLM_MODEL,
    timeout=60,  # model im lặng quá 60 giây thì báo lỗi, để không giữ khóa phiên mãi
    max_retries=1,
)


async def stream(history: list[tuple[str, str]]):
    async for chunk in model.astream([("system", SYSTEM_PROMPT), *history]):
        if chunk.text:
            yield chunk.text
