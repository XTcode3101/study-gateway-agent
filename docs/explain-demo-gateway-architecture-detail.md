# Demo Gateway: kiến trúc chi tiết

Đọc nhanh trước: [bản tổng quan](explain-demo-gateway-architecture-overview.md). Viết ngày 30/12/2026 từ toàn bộ code trong `main.py`, `gateway/`, `web/` và `tests/`. Số dòng ghi dạng `file:dòng`; code đổi thì số dòng có thể lệch.

**Mục lục**

- [0. Yêu cầu và phạm vi](#0-yêu-cầu-và-phạm-vi)
- [1. Hệ thống làm gì](#1-hệ-thống-làm-gì)
- [2. Tư duy thiết kế](#2-tư-duy-thiết-kế)
- [3. Các module chính](#3-các-module-chính)
- [4. Các luồng nghiệp vụ chính](#4-các-luồng-nghiệp-vụ-chính)
- [5. Các logic chính](#5-các-logic-chính)
- [6. Giới hạn và điểm cần biết](#6-giới-hạn-và-điểm-cần-biết)
- [7. Nhiệm vụ các file và folder](#7-nhiệm-vụ-các-file-và-folder)

## 0. Yêu cầu và phạm vi

Dự án là bản demo để **hiểu kiến trúc gateway**, nên ưu tiên code ngắn, dễ đọc nhưng chạy được thật.

- Lõi chat chỉ gọi model kèm lịch sử, chưa có tool.
- Lịch sử tự lưu bằng SQLite.
- Trang web chat đơn giản, tự nối vào gateway.
- Gateway tự nối ra Telegram và Discord bằng token của người dùng.
- Model cấu hình theo định dạng OpenAI, nên dùng được OpenRouter và các dịch vụ tương thích.
- Gateway ở cổng 4031, trang web ở cổng 4032.

**Ngoài phạm vi:** nhiều người dùng, đăng nhập, tool, gửi ảnh và triển khai lên máy chủ công khai.

## 1. Hệ thống làm gì

Một người trò chuyện với một trợ lý AI từ ba nơi: trang web, Telegram và Discord. Gateway là tiến trình Python duy nhất đứng giữa. Nó giữ kết nối, lịch sử và thứ tự xử lý; model chỉ việc trả lời.

```mermaid
flowchart LR
    WEB["Trang web<br/>:4032"] -->|"WebSocket, nối VÀO"| GW["Gateway<br/>:4031"]
    GW -->|"HTTPS long-polling, nối RA"| TG["Telegram"]
    GW -->|"WebSocket, nối RA"| DC["Discord"]
    GW --> DB[("SQLite<br/>chat.db")]
    GW -->|"API kiểu OpenAI"| LLM["Dịch vụ model"]
```

- **WebSocket** là kết nối giữ mở, hai bên gửi cho nhau bất cứ lúc nào.
- **Long-polling** là hỏi "có tin mới không?" rồi chờ; có tin thì được trả lời ngay, hết giờ thì hỏi lại.

## 2. Tư duy thiết kế

Bốn nguyên tắc dưới đây giải thích vì sao code được chia như hiện tại.

### 2.1 Kênh chat chỉ là cửa ra vào

Mọi kênh đều rút gọn tin nhắn về đúng hai thứ, **khóa phiên** và **nội dung**, rồi gọi cùng một hàm lõi. Nhờ vậy thêm kênh mới không phải sửa lõi hay agent. Cái giá là những thứ riêng của từng app, như ảnh hay nút bấm, không đi qua được lõi. Khi sửa code, đừng để lõi phải hỏi "tin này từ kênh nào?".

Trong code: `handle_message` (`gateway/core.py:13`), được gọi từ `gateway/channels/web.py:44` và `gateway/channels/telegram.py:56`.

### 2.2 Khóa phiên khác địa chỉ trả lời

"Tin thuộc cuộc trò chuyện nào" và "trả lời về đâu" là hai câu hỏi khác nhau. Khóa phiên đi vào lõi; địa chỉ thì kênh tự giữ. Tách như vậy nên tin nhắn riêng trên Telegram và trang web dùng chung lịch sử, mà câu trả lời vẫn về đúng nơi đã hỏi. Cái giá là lõi không thể tự gửi tin sang một kênh khác.

Trong code: khóa ở `gateway/session_key.py:8`, địa chỉ ở `gateway/channels/telegram.py:38`.

### 2.3 Lõi chỉ báo, không gửi

Khi có chữ mới, lõi phát một **sự kiện** và không quan tâm ai nghe. Kênh web đăng ký nghe rồi chuyển cho mọi trang đang mở. Vì thế lõi không chứa dòng nào về WebSocket, và test có thể nghe sự kiện mà không cần mạng. Người nghe chạy ngay tại chỗ, nên phải nhanh và không được chờ.

Trong code: `publish` (`gateway/events.py:12`), kênh web đăng ký ở `gateway/channels/web.py:29`.

### 2.4 Một kênh hỏng không kéo kênh khác

Mỗi kênh tự bắt lỗi của mình rồi thử lại. Tin nhắn được xử lý ở chế độ chạy nền, nên kênh vẫn nhận tin khác trong lúc chờ model. Việc phụ như báo "đang gõ" cũng chạy nền, vì nó chậm hay lỗi thì tin chính vẫn phải được xử lý.

Trong code: `run_in_background` (`gateway/channels/common.py:13`), vòng thử lại ở `gateway/channels/telegram.py:80` và `gateway/channels/discord_bot.py:69`.

## 3. Các module chính

Mũi tên là chiều gọi. Các kênh biết lõi, nhưng lõi không biết kênh nào.

```mermaid
flowchart TB
    MAIN["main"] --> WEB["Kênh web"] & TG["Kênh Telegram"] & DC["Kênh Discord"]
    TG & DC --> KEY["Khóa phiên"]
    WEB & TG & DC --> CORE["Lõi"]
    CORE --> STORE["Kho hội thoại"] & AGENT["Agent"] & EV["Sự kiện"]
    EV -.-> WEB
    WEB --> STORE
```

### 3.1 Lõi

Nhận một tin của một phiên và trả về câu trả lời hoàn chỉnh. Trên đường đi, nó xếp hàng, lưu tin, gọi agent và phát sự kiện. Nằm ở `gateway/core.py`; điểm vào là `handle_message` (`gateway/core.py:13`).

### 3.2 Khóa phiên

Tạo chuỗi định danh cho mỗi cuộc trò chuyện. File chỉ có vài dòng nhưng được tách riêng, vì đây là quy tắc quyết định lịch sử nào gộp, lịch sử nào tách. Nằm ở `gateway/session_key.py`.

| Tin đến từ | Khóa phiên |
| :--- | :--- |
| Web mặc định, nhắn riêng Telegram hoặc Discord | `main` |
| Nút "Chat mới" trên web | `web:<mã ngẫu nhiên>` |
| Nhóm Telegram | `telegram:group:<id>` |
| Chủ đề con (*topic*) trong nhóm Telegram | `telegram:group:<id>:topic:<id>` |
| Kênh hoặc thread Discord | `discord:channel:<id>` |

### 3.3 Kho hội thoại

Lưu mọi tin vào một bảng SQLite gồm phiên, vai (`user` hoặc `assistant`) và nội dung. Từ bảng này lấy ra lịch sử của một phiên và danh sách phiên cho trang web. Nằm ở `gateway/store.py`; các điểm vào là `save` (`gateway/store.py:10`), `history` (`gateway/store.py:14`) và `sessions` (`gateway/store.py:23`).

### 3.4 Agent

Nhận lịch sử, trả chữ dần. Hiện tại chỉ gọi model qua LangChain. Muốn thay bằng agent có tool thì giữ nguyên hàm `stream` (`gateway/agent.py:20`), phần còn lại không phải sửa.

### 3.5 Sự kiện

Danh sách người nghe và hai hàm: đăng ký và phát. Nằm ở `gateway/events.py`. Có năm loại dữ liệu gửi tới trang web: `user` (có tin mới), `delta` (thêm vài chữ), `done` (xong, kèm bản đầy đủ), `sessions` (danh sách phiên) và `history` (trả lời yêu cầu tải lịch sử, không phải sự kiện của lõi).

### 3.6 Các kênh

Nằm ở `gateway/channels/`, mỗi kênh một file và có hàm `run()`. Kênh Telegram và Discord cùng làm ba bước, có đánh số trong code: kiểm tra người gửi, tính khóa phiên, đưa vào lõi rồi gửi trả. Kênh web gọn hơn vì ứng dụng tự nói mình muốn phiên nào.

### 3.7 Trang web chat

Ứng dụng riêng chạy trong trình duyệt, viết bằng HTML, CSS và JavaScript thuần. Nó không giữ dữ liệu: mở lên thì xin lịch sử từ gateway, sau đó vẽ theo sự kiện. Nằm ở `web/`; điểm vào là `connect` và `onEvent` trong `web/app.js`.

### 3.8 Cấu hình và khởi động

`gateway/config.py` là nơi duy nhất đọc file `.env`. `main.py` chạy ba kênh cùng lúc trong một tiến trình (`main.py:9`).

## 4. Các luồng nghiệp vụ chính

### 4.1 Chat từ trang web

```mermaid
sequenceDiagram
    participant W as Trang web
    participant K as Kênh web
    participant C as Lõi
    participant S as Kho
    participant A as Agent

    W->>K: chat {session, text}
    K->>C: chạy nền
    Note over C: chờ tới lượt của phiên
    C->>S: lưu tin người dùng
    C-->>W: user, sessions
    C->>A: 40 tin gần nhất
    loop có chữ mới
        A-->>C: vài chữ
        C-->>W: delta
    end
    C->>S: lưu câu trả lời
    C-->>W: done (bản đầy đủ)
```

1. Bạn gửi tin. Trang web khóa nút gửi của phiên đó cho tới khi có câu trả lời (`web/app.js:89`).
2. Kênh web cho lõi chạy nền rồi quay lại nhận tin khác ngay (`gateway/channels/web.py:44`).
3. Lõi xử lý và phát sự kiện. Sự kiện tới **mọi** trang web đang mở; trang nào không mở phiên đó thì chỉ cập nhật cột danh sách.
4. Khi nhận `done`, trang web thay nội dung đang hiện bằng bản đầy đủ (`web/app.js:64`). Lỡ thiếu vài chữ giữa chừng thì kết quả cuối vẫn đúng.

### 4.2 Nhắn trên Telegram rồi mở web nói tiếp

1. Gateway hỏi Telegram, nhận được tin rồi cho xử lý nền (`gateway/channels/telegram.py:76`).
2. Kênh kiểm tra người gửi là chủ (`gateway/channels/telegram.py:32`).
3. Đây là tin nhắn riêng nên khóa là `main`, trùng với phiên trang web mở sẵn.
4. Lõi xử lý. Trang web đang mở sẽ thấy đoạn chat chạy trực tiếp.
5. Kênh Telegram nhận câu trả lời hoàn chỉnh và gửi về `chat_id` đã giữ.

Telegram chỉ nhận bản cuối, không hiện chữ dần. Tin gõ từ web cũng không được gửi sang Telegram.

### 4.3 Gọi bot trong nhóm

- **Telegram:** bot trả lời khi được `@mention` (không phân biệt hoa thường) hoặc khi bạn reply tin của bot (`gateway/channels/telegram.py:42`). Nếu nhóm có topic, mã topic vừa nằm trong khóa phiên, vừa nằm trong địa chỉ trả lời.
- **Discord:** bot chỉ trả lời khi được `@mention` (`gateway/channels/discord_bot.py:30`). Thread có ID riêng nên tự thành một phiên.
- Cả hai kênh bỏ phần `@mention` và ghép tên người gửi vào đầu tin, ví dụ `An: chào`.

Tin không gọi bot thì bị bỏ qua, không lưu làm ngữ cảnh.

### 4.4 Người lạ nhắn cho bot

Kênh so ID người gửi với `TELEGRAM_USER_ID` hoặc `DISCORD_USER_ID`. Không khớp thì bot trả về ID của người đó (chỉ khi nhắn riêng) và dừng. Trong nhóm thì bot im lặng. Chưa điền ID thì **không ai** dùng được bot, kể cả chủ; đó cũng là cách lấy ID lần đầu.

### 4.5 Hai tin đến cùng lúc

Cùng phiên thì tin sau chờ tin trước xong. Khác phiên thì chạy song song. Chi tiết ở [mục 5.1](#51-hai-tin-cùng-phiên-đến-cùng-lúc).

### 4.6 AI hoặc mạng gặp lỗi

| Tình huống | Hệ thống làm gì | Bạn thấy gì |
| :--- | :--- | :--- |
| Model lỗi hoặc trả về rỗng | Giữ tin của bạn, không lưu câu báo lỗi | "⚠️ Lỗi khi gọi model…" |
| Model im lặng quá 60 giây | Coi là lỗi sau khi thử lại 1 lần | Như trên |
| Trang web mất kết nối | Nối lại sau 1 giây rồi tải lại lịch sử | Dòng "Chưa nối được Gateway…" |
| Telegram mất kết nối | Hỏi lại sau 5 giây, từ đúng tin đang dở | Tin tới muộn hơn |
| Discord chưa nối được | Thử lại sau 30 giây | Bot chưa trực tuyến |
| Token Discord sai | Tắt kênh Discord, kênh khác vẫn chạy | Dòng báo trong log |

### 4.7 Luồng vận hành

1. Đọc `.env`. Thiếu một trong ba biến `LLM_*` thì dừng và báo tên biến (`gateway/config.py:14`).
2. Mở hoặc tạo `chat.db`.
3. Chạy ba kênh cùng lúc. Kênh nào thiếu token thì tự bỏ qua.
4. Trang web chạy bằng một lệnh riêng, vì với gateway nó chỉ là một ứng dụng bên ngoài.

## 5. Các logic chính

### 5.1 Hai tin cùng phiên đến cùng lúc

Mỗi phiên có một khóa (*lock*, cơ chế chỉ cho một việc chạy tại một thời điểm). Lõi giữ khóa từ lúc lưu tin tới lúc có câu trả lời (`gateway/core.py:15`). Nhờ vậy lịch sử luôn theo thứ tự hỏi, đáp, hỏi, đáp.

Để thứ tự này đúng, kênh **không được chờ việc gì khác** trước khi gọi lõi. Đó là lý do báo "đang gõ" chạy nền (`gateway/channels/telegram.py:54`, `gateway/channels/discord_bot.py:48`). Nếu chờ nó, hai tin gửi nhanh có thể đảo chỗ.

### 5.2 Ai được dùng bot

| Cửa vào | Kiểm tra | Chỗ kiểm |
| :--- | :--- | :--- |
| Telegram, Discord | ID người gửi phải là của chủ | `gateway/channels/telegram.py:32`, `gateway/channels/discord_bot.py:35` |
| Trình duyệt | Trang phải mở từ cổng 4032 trên chính máy này | `gateway/channels/web.py:22` |
| Script trên máy | Không kiểm tra | `gateway/channels/web.py:22` |

Trình duyệt luôn gửi kèm *Origin* (địa chỉ trang đang mở), nên một trang web lạ không thể lén nối vào gateway. Script không gửi Origin và được cho qua. Gateway chỉ mở trên `127.0.0.1`, tức là máy khác không vào được.

### 5.3 Không mất và không xử lý trùng tin Telegram

Mỗi lần hỏi, gateway gửi kèm số thứ tự tin tiếp theo (*offset*). Telegram coi đó là lời xác nhận đã nhận các tin trước. Số này nằm ngoài vòng thử lại (`gateway/channels/telegram.py:68`), nên rớt mạng rồi nối lại vẫn hỏi tiếp từ chỗ cũ.

Số này chỉ nằm trong bộ nhớ. Tắt gateway đúng lúc vừa nhận tin thì tin đó có thể mất hoặc được xử lý lại. Muốn chắc chắn hơn, cần lưu tin xuống đĩa trước khi xác nhận.

### 5.4 Lịch sử gửi cho model

Chỉ 40 tin gần nhất của phiên được gửi (`gateway/config.py:38`). Tin cũ hơn vẫn nằm trong kho nhưng model không thấy, và trang web cũng chỉ hiện 40 tin này. Câu báo lỗi không được lưu, để model không đọc nhầm nó như lời của mình.

### 5.5 Nội dung lạ trong tin nhắn

- Trang web đặt nội dung dưới dạng chữ thuần (`web/app.js:76`), nên mã HTML trong tin không chạy được.
- Câu trả lời gửi lên Discord không thể tag `@everyone` (`gateway/channels/discord_bot.py:14`).
- Câu trả lời dài được cắt thành nhiều tin: 4000 ký tự với Telegram, 2000 với Discord.

### 5.6 Mở trang khi câu trả lời đang chạy dở

Trang vừa mở không biết phần chữ đã phát trước đó. Nó hiện "…" và chờ bản đầy đủ ở sự kiện `done`, thay vì hiện một câu cụt đầu (`web/app.js:52`).

## 6. Giới hạn và điểm cần biết

Đây là các đánh đổi có chủ ý để giữ code ngắn. Phần Discord mới được kiểm bằng test giả lập, chưa chạy với Discord thật.

- **Chat từ web vào phiên của nhóm:** câu trả lời chỉ hiện trên web, không gửi vào nhóm, nhưng vẫn nằm trong lịch sử của nhóm đó.
- **Không có hàng đợi trên đĩa:** tắt gateway giữa chừng thì mất câu trả lời đang chạy.
- **Gửi tin ra app chat bị lỗi thì không gửi lại**, dù câu trả lời đã được lưu và xem được trên web (`gateway/channels/telegram.py:59`).
- **Script trên máy đọc và ghi được mọi phiên**, vì cổng web không có đăng nhập.
- **Chỉ xử lý chữ:** ảnh, file và chú thích ảnh bị bỏ qua.
- **Tin dài bị cắt đúng số ký tự**, có thể rơi vào giữa từ.
- **Cổng 4031 viết ở hai nơi:** `gateway/config.py:34` và `web/app.js:2`. Đổi thì phải đổi cả hai.
- **Khóa của phiên không được dọn**, nên bộ nhớ tăng rất chậm theo số phiên.

## 7. Nhiệm vụ các file và folder

**`gateway/`**: lõi và các phần dùng chung.

| File | Làm gì |
| :--- | :--- |
| `gateway/core.py` | Đường đi chung của mọi tin nhắn. `handle_message` khóa phiên, lưu, gọi agent, phát sự kiện |
| `gateway/session_key.py` | Quy tắc gộp và tách lịch sử. `MAIN`, `telegram_group`, `discord_channel` |
| `gateway/store.py` | Đọc và ghi SQLite. `save`, `history`, `sessions` |
| `gateway/agent.py` | Gọi model. `stream` trả chữ dần |
| `gateway/events.py` | Loa thông báo của lõi. `subscribe`, `publish` |
| `gateway/config.py` | Đọc `.env`, giữ cổng và giới hạn |

**`gateway/channels/`**: các kênh chat.

| File | Làm gì |
| :--- | :--- |
| `gateway/channels/web.py` | Nhận ứng dụng nối vào. `on_client` xử lý yêu cầu, `forward_event` chuyển sự kiện |
| `gateway/channels/telegram.py` | Hỏi tin và trả lời Telegram. `run`, `on_message`, `call` |
| `gateway/channels/discord_bot.py` | Nối và trả lời Discord. `run`, `on_message` |
| `gateway/channels/common.py` | Việc chung của các kênh. `run_in_background`, `split_text` |

**`web/`**: trang web chat.

| File | Làm gì |
| :--- | :--- |
| `web/app.js` | Kết nối, xử lý sự kiện, vẽ giao diện. `connect`, `onEvent`, `openSession` |
| `web/index.html`, `web/style.css` | Khung trang và kiểu dáng |

**Còn lại**

- `main.py`: điểm khởi động, chạy ba kênh cùng lúc.
- `tests/test_gateway.py`: 15 test, chạy bằng `python -m unittest`, không cần mạng hay khóa. Mỗi tên test là một điều gateway hứa.
- `.env.example`, `requirements.txt`: mẫu cấu hình và danh sách thư viện.
- `gateway/__init__.py`, `gateway/channels/__init__.py`, `tests/__init__.py`: đánh dấu folder là gói Python.
