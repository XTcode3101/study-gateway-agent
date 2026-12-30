# Demo Gateway

Một dự án nhỏ, chạy được thật, giải thích cách đặt **Gateway** đứng giữa các kênh chat và AI agent. Dành cho người muốn hiểu kiến trúc này trước khi đọc các hệ thống lớn.

> Dự án có sẵn [AGENTS.md](AGENTS.md): mở dự án bằng coding agent của bạn (Claude Code, Codex, Cursor…) rồi hỏi, agent sẽ đọc file này để hiểu dự án và biết tìm chi tiết ở đâu.

## Dự án để làm gì

Nhiều ứng dụng AI để giao diện nối thẳng vào agent. Muốn thêm Telegram hay Discord thì phải làm lại phần kết nối, lịch sử và xếp hàng cho từng nơi.

Dự án này đặt một **Gateway** ở giữa, giống như tổng đài. Mọi kênh nói chuyện với Gateway; Gateway giữ lịch sử, xếp hàng tin nhắn rồi mới gọi agent. Nhờ vậy bạn nhắn trên Telegram rồi mở web hỏi tiếp, AI vẫn nhớ.

> **Kênh chat chỉ là cửa ra vào. Cuộc trò chuyện nằm ở Gateway.**

Code được giữ ngắn để đọc hết trong một buổi. Đây là bản demo cho **một người dùng, chạy trên máy cá nhân**, không phải sản phẩm để mở ra Internet.

## Kiến trúc chính

```mermaid
flowchart LR
    WEB["Trang web chat"] -->|"tự nối VÀO"| CH
    subgraph GW["Gateway"]
        CH["Các kênh"] --> CORE["Lõi: xếp hàng theo phiên"]
        CORE --> STORE[("Lịch sử SQLite")]
        CORE --> AGENT["Agent"]
    end
    CH -->|"tự nối RA"| TG["Telegram"]
    CH -->|"tự nối RA"| DC["Discord"]
    AGENT --> LLM["Model AI"]
```

Mũi tên giữa Gateway và bên ngoài là chiều **mở kết nối**. Gateway tự tìm đến Telegram và Discord, nên máy bạn không phải mở cổng nào ra Internet.

| Phần | Làm gì |
| :--- | :--- |
| `gateway/channels/` | Mỗi file nói chuyện với một kênh: web, Telegram, Discord |
| `gateway/session_key.py` | Quyết định tin nhắn thuộc cuộc trò chuyện nào |
| `gateway/core.py` | Đường đi chung của mọi tin: xếp hàng, lưu, gọi agent |
| `gateway/store.py` | Lưu lịch sử vào SQLite, một cơ sở dữ liệu nằm gọn trong một file |
| `gateway/agent.py` | Gửi lịch sử cho model, trả chữ dần |
| `gateway/events.py` | Báo tin mới cho trang web đang mở |
| `web/` | Trang web chat, một ứng dụng riêng nối vào Gateway |

**Nên đọc code theo thứ tự:** `session_key.py` → `core.py` → `channels/telegram.py` → `channels/web.py`.

## Luồng hoạt động chính

**Chat từ trang web.** Bạn gửi câu hỏi → Gateway lưu lại, gửi lịch sử cho model → bạn thấy câu trả lời hiện dần. Tải lại trang vẫn còn nguyên cuộc trò chuyện.

**Nhắn Telegram rồi mở web nói tiếp.** Tin nhắn riêng ở mọi kênh đều vào cùng một *phiên* (một cuộc trò chuyện có lịch sử riêng), nên đổi kênh vẫn tiếp được mạch chuyện. Tin gõ trên web thì không hiện bên Telegram.

**Gọi bot trong nhóm.** Bot im lặng tới khi được gọi tên. Mỗi nhóm có phiên riêng, nên chuyện trong nhóm không lẫn với tin nhắn riêng của bạn.

```mermaid
sequenceDiagram
    participant K as Kênh (web, Telegram, Discord)
    participant C as Lõi
    participant S as Lịch sử
    participant A as Agent

    K->>C: khóa phiên + nội dung
    Note over C: cùng phiên thì chờ tới lượt
    C->>S: lưu câu hỏi
    C->>A: lịch sử gần đây
    A-->>C: chữ hiện dần
    C->>S: lưu câu trả lời
    C-->>K: câu trả lời
    Note over K: kênh tự nhớ phải gửi về đâu
```

## Cài đặt và chạy

### Yêu cầu

- Python **3.12** trở lên.
- Một API model theo **định dạng OpenAI**, ví dụ OpenRouter.
- Tùy chọn: token bot Telegram hoặc Discord. Không có thì vẫn dùng được trang web.

### Cài đặt

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

macOS, Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### Cấu hình

Mở file `.env` và điền. File này chứa khóa bí mật và đã được `.gitignore` bỏ qua, đừng đưa nó lên git.

| Biến | Bắt buộc? | Để làm gì |
| :--- | :--- | :--- |
| `LLM_API_KEY` | Có | Khóa API của model |
| `LLM_BASE_URL` | Có | Địa chỉ API, file mẫu điền sẵn OpenRouter |
| `LLM_MODEL` | Có | Tên model |
| `TELEGRAM_TOKEN` | Không | Token bot Telegram |
| `TELEGRAM_USER_ID` | Khi dùng Telegram | ID của bạn; bot chỉ phục vụ ID này |
| `DISCORD_TOKEN` | Không | Token bot Discord |
| `DISCORD_USER_ID` | Khi dùng Discord | ID của bạn; bot chỉ phục vụ ID này |
| `CHAT_DB` | Không | Đường dẫn file lịch sử, mặc định là `chat.db` |

**Telegram**

1. Nhắn `/newbot` cho [@BotFather](https://t.me/BotFather), lấy token điền vào `TELEGRAM_TOKEN`, rồi chạy Gateway.
2. Nhắn thử cho bot. Bot trả lại ID của bạn; điền vào `TELEGRAM_USER_ID` rồi chạy lại Gateway.
3. Muốn dùng trong nhóm: thêm bot vào nhóm, rồi reply hoặc `@mention` bot.

**Discord**

1. Tạo ứng dụng ở [Discord Developer Portal](https://discord.com/developers/applications), lấy token ở mục **Bot** và mời bot vào server.
2. Lấy ID giống như Telegram: nhắn riêng cho bot rồi điền `DISCORD_USER_ID`.
3. Trong kênh, `@mention` bot để hỏi.

### Chạy

Mở hai cửa sổ dòng lệnh, cả hai đều đã kích hoạt `.venv`.

```bash
python main.py
```

Chạy đúng thì sau vài giây bạn thấy:

```text
[web] chờ ứng dụng nối vào ws://127.0.0.1:4031
```

```bash
python -m http.server 4032 --bind 127.0.0.1 -d web
```

Mở http://127.0.0.1:4032 và bắt đầu chat.

### Kiểm thử

```bash
python -m unittest
```

Test dùng model giả nên không cần mạng, khóa hay token. Vài dòng báo lỗi hiện ra là do test cố ý tạo lỗi; kết quả đúng là chữ `OK`.

### Lỗi hay gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| :--- | :--- | :--- |
| `Thiếu LLM_... trong file .env` | Chưa tạo hoặc chưa điền `.env` | Làm lại bước cấu hình |
| Web báo "Chưa nối được Gateway" | `main.py` chưa chạy, hoặc mở web sai địa chỉ | Chạy `main.py` và mở đúng cổng 4032 |
| "Lỗi khi gọi model" | Sai khóa, sai tên model hoặc mất mạng | Xem dòng `[agent] lỗi` ở cửa sổ Gateway |
| Bot chỉ trả lại ID | `*_USER_ID` trống hoặc sai | Điền ID đó vào `.env` rồi chạy lại |
| Bot Telegram không nghe `@mention` trong nhóm | Chế độ riêng tư của bot | Tắt `/setprivacy` ở @BotFather rồi thêm lại bot vào nhóm |

## Nguồn và dự án tham khảo

Ý tưởng khóa phiên, phiên chính dùng chung và địa chỉ trả lời tách riêng được học từ [OpenClaw](https://github.com/openclaw/openclaw) (MIT). Dự án này viết lại từ đầu ở quy mô nhỏ, không chép mã của OpenClaw.

| Thư viện | Giấy phép | Dùng để làm gì |
| :--- | :--- | :--- |
| [langchain-openai](https://github.com/langchain-ai/langchain) `>=1.0` | MIT | Gọi model |
| [websockets](https://github.com/python-websockets/websockets) `>=15` | BSD-3-Clause | Cổng cho trang web nối vào |
| [httpx](https://github.com/encode/httpx) `>=0.27` | BSD-3-Clause | Gọi API Telegram |
| [discord.py](https://github.com/Rapptz/discord.py) `>=2.5` | MIT | Kết nối Discord |
| [python-dotenv](https://github.com/theskumar/python-dotenv) `>=1.0` | BSD-3-Clause | Đọc file `.env` |

## Giấy phép

[MIT](LICENSE)

## Tài liệu thêm

- [Kiến trúc tổng quan](docs/explain-demo-gateway-architecture-overview.md): đọc trong 5 phút, không cần biết code.
- [Kiến trúc chi tiết](docs/explain-demo-gateway-architecture-detail.md): tư duy thiết kế, từng luồng, các quy tắc và giới hạn.
- [AGENTS.md](AGENTS.md): bản đồ và quy tắc cho coding agent.
