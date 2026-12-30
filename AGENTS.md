# AGENTS.md: Demo Gateway

Bản demo dạy kiến trúc gateway đứng giữa kênh chat (web, Telegram, Discord) và AI agent. `README.md` dành cho người; file này dành cho agent sắp sửa code.

**Ưu tiên số một là dễ hiểu.** Người đọc phải nắm được kiến trúc bằng cách đọc code. Chọn cách viết ngắn và thẳng; không thêm lớp trừu tượng khi chưa có hai chỗ thật sự cần nó.

## 1. Bản đồ dự án

| Đường dẫn | Làm gì | Điểm vào chính |
| :--- | :--- | :--- |
| `main.py` | Chạy mọi kênh trong một tiến trình | `main` |
| `gateway/core.py` | Đường đi chung của mọi tin nhắn | `handle_message` |
| `gateway/session_key.py` | Quy tắc gộp/tách lịch sử | `MAIN`, `telegram_group`, `discord_channel` |
| `gateway/store.py` | SQLite | `save`, `history`, `sessions` |
| `gateway/agent.py` | Gọi model | `stream` |
| `gateway/events.py` | Phát sự kiện từ lõi | `subscribe`, `publish` |
| `gateway/config.py` | Đọc `.env`, cổng, giới hạn | `required` |
| `gateway/channels/web.py` | Ứng dụng nối vào qua WebSocket `:4031` | `run`, `on_client` |
| `gateway/channels/telegram.py` | Nối ra Telegram, long-polling | `run`, `on_message` |
| `gateway/channels/discord_bot.py` | Nối ra Discord | `run`, `on_message` |
| `gateway/channels/common.py` | Việc chung của các kênh | `run_in_background`, `split_text` |
| `web/` | Trang chat thuần HTML/CSS/JS, cổng `4032` | `connect`, `onEvent` trong `app.js` |
| `tests/test_gateway.py` | Test không cần mạng | `python -m unittest` |

Phụ thuộc: `langchain-openai>=1.0`, `websockets>=15`, `httpx>=0.27`, `discord.py>=2.5`, `python-dotenv>=1.0`. Cần Python 3.12+ (`sqlite3.connect(autocommit=...)`).

## 2. Quy tắc phải giữ khi sửa code

1. **Mọi tin nhắn đi qua `handle_message(session, text)`.** Kênh không tự gọi `agent.stream` hay `store.save`. (§2.1)
2. **`core.py` và `agent.py` không được biết tin đến từ kênh nào.** Không import từ `gateway/channels/`, không thêm nhánh `if` theo tên kênh. (§2.1)
3. **Khóa phiên khác địa chỉ trả lời.** Khóa chỉ tạo trong `session_key.py`; địa chỉ (`chat_id`, topic, channel) nằm lại trong kênh. Không tách chuỗi khóa để lấy địa chỉ. (§2.2)
4. **Không `await` việc gì giữa lúc nhận tin và lúc gọi `handle_message`.** Làm vậy thì tin gửi nhanh có thể đảo thứ tự. Việc phụ như báo "đang gõ" đưa vào `run_in_background`. (§5.1)
5. **Kiểm tra người gửi trước khi gọi lõi.** Chưa cấu hình `*_USER_ID` thì từ chối tất cả, không được chuyển thành mở cho mọi người. (§5.2)
6. **Kênh tự bắt lỗi của mình.** Một kênh hỏng không được làm dừng tiến trình hay kênh khác. (§2.4)
7. **Giữ `offset` của Telegram ngoài vòng thử lại,** nếu không sẽ xử lý trùng tin sau khi rớt mạng. (§5.3)
8. **Hàm nghe sự kiện phải chạy nhanh và không `await`.** (§2.3)
9. **Trang web chỉ hiện nội dung bằng `textContent`,** không dùng `innerHTML`. (§5.5)

**Thêm một kênh mới:** đọc biến trong `config.py` và `.env.example` → thêm hàm khóa phiên nếu kênh có nhóm → viết `gateway/channels/<tên>.py` với `run()` theo ba bước có đánh số như `telegram.py` → thêm một dòng vào `main.py` → thêm nhãn vào `LABELS` trong `web/app.js` → thêm test.

## 3. Lệnh

Chạy từ gốc dự án, đã kích hoạt `.venv`.

```bash
pip install -r requirements.txt                      # cài
python -m unittest                                   # test
python main.py                                       # gateway, cổng 4031
python -m http.server 4032 --bind 127.0.0.1 -d web   # trang web, cổng 4032
```

Biến cấu hình, đều đọc trong `gateway/config.py`:

- **Bắt buộc:** `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`.
- **Tùy chọn:** `TELEGRAM_TOKEN`, `TELEGRAM_USER_ID`, `DISCORD_TOKEN`, `DISCORD_USER_ID`, `CHAT_DB`.

Không đọc, in ra hay commit `.env` và `chat.db`. Không in URL gọi Telegram vào log, vì URL chứa token.

## 4. Luồng chính

- **Chat từ web:** `app.js` → `web.on_client` → `run_in_background` → `core.handle_message` → `agent.stream` → `events.publish` → `web.forward_event` → `app.js onEvent`.
- **Nhắn Telegram:** `telegram.run` → `on_message` (kiểm người gửi → khóa phiên) → `core.handle_message` → `split_text` → `call("sendMessage")`.
- **Nhắn Discord:** `discord_bot.on_message` (kiểm người gửi → khóa phiên) → `core.handle_message` → `split_text` → `channel.send`.
- **Model lỗi:** `core.handle_message` bắt lỗi → trả `ERROR_REPLY`, không lưu → phát `done`.

## 5. Đọc sâu: explain-demo-gateway-architecture-detail.md

File: [`docs/explain-demo-gateway-architecture-detail.md`](docs/explain-demo-gateway-architecture-detail.md). Đừng đọc cả file. Tìm mục bằng mục lục đầu file hoặc grep `^## ` và `^### `, rồi đọc đúng mục đó.

| Cần làm | Đọc mục |
| :--- | :--- |
| Hiểu vì sao code chia như vậy | §2 "Tư duy thiết kế" |
| Đổi cách gộp/tách lịch sử | §3.2 "Khóa phiên", §2.2 "Khóa phiên khác địa chỉ trả lời" |
| Thay agent, thêm tool | §3.4 "Agent", §5.4 "Lịch sử gửi cho model" |
| Thêm kênh mới | §3.6 "Các kênh", §2.4 "Một kênh hỏng không kéo kênh khác" |
| Sửa trang web hoặc giao thức WebSocket | §4.1 "Chat từ trang web", §3.5 "Sự kiện", §5.6 "Mở trang khi câu trả lời đang chạy dở" |
| Sửa cách bot nghe trong nhóm | §4.3 "Gọi bot trong nhóm" |
| Đụng tới xếp hàng, thứ tự tin | §5.1 "Hai tin cùng phiên đến cùng lúc" |
| Đụng tới quyền dùng bot, cổng web | §5.2 "Ai được dùng bot", §4.4 "Người lạ nhắn cho bot" |
| Sửa lỗi mất tin, trùng tin | §5.3 "Không mất và không xử lý trùng tin Telegram" |
| Sửa xử lý lỗi, nối lại | §4.6 "AI hoặc mạng gặp lỗi" |

**Thứ tự đọc cho một thay đổi:** §7 (file nào) → mở code → mục luồng §4.x → quy tắc §5.x → §6 "Giới hạn và điểm cần biết", để không "sửa" nhầm một đánh đổi có chủ ý.

Số dòng trong bản chi tiết có thể đã lệch. Mở code xác nhận trước khi dựa vào.

## 6. Sau khi sửa code

1. Chạy `python -m unittest`. Thêm test cho hành vi mới; đặt tên test như một lời hứa của gateway.
2. Sửa giao diện hoặc giao thức thì mở trang web thử một lượt chat thật.
3. Hành vi đổi thì cập nhật mục §4.x hoặc §5.x tương ứng của bản chi tiết, rồi kiểm lại README và file này.
