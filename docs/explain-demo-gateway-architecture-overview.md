# Demo Gateway: kiến trúc tổng quan

Viết ngày 30/12/2026. Cần sâu hơn: [bản chi tiết](explain-demo-gateway-architecture-detail.md).

## 1. Hệ thống làm gì

Demo Gateway cho bạn trò chuyện với **một** trợ lý AI từ **nhiều** nơi: trang web, Telegram và Discord. Ở giữa là **Gateway**, một chương trình chạy nền giống như tổng đài. Nó nhận tin từ mọi nơi, nhớ lịch sử, hỏi AI rồi trả lời về đúng chỗ.

Dự án dùng để học, nên code ngắn và chỉ giữ những phần làm nên ý tưởng. Nó chạy trên máy của bạn và phục vụ một người.

```mermaid
flowchart LR
    U["Bạn"] --> WEB["Trang web chat"]
    U --> TG["Telegram"]
    U --> DC["Discord"]
    WEB -->|"web tự nối vào"| GW["Gateway"]
    GW -->|"Gateway tự nối ra"| TG
    GW -->|"Gateway tự nối ra"| DC
    GW --> LLM["Dịch vụ model AI"]
```

Mũi tên chỉ bên **chủ động mở kết nối**. Trang web tự tìm đến Gateway, còn với Telegram và Discord thì Gateway tự tìm đến họ. Nhờ vậy máy của bạn không phải mở cổng nào ra Internet.

## 2. Các module chính

```mermaid
flowchart TB
    WEB["Kênh web"] --> CORE["Lõi"]
    TG["Kênh Telegram"] --> CORE
    DC["Kênh Discord"] --> CORE
    TG --> KEY["Khóa phiên"]
    DC --> KEY
    CORE --> STORE["Kho hội thoại"]
    CORE --> AGENT["Agent"]
    CORE --> EV["Sự kiện"]
    EV -.->|"báo tin mới"| WEB
```

- **Các kênh**: mỗi kênh biết cách nói chuyện với đúng một nơi. Kênh nhận tin, kiểm tra người gửi, rồi đưa về cùng một dạng cho lõi.
- **Khóa phiên**: trả lời câu hỏi "tin này thuộc cuộc trò chuyện nào?". Hai tin cùng khóa thì chung lịch sử.
- **Lõi**: nơi mọi tin nhắn đều đi qua. Nó xếp hàng, lưu tin, gọi agent và báo kết quả.
- **Kho hội thoại**: giữ lịch sử trong một file cơ sở dữ liệu nhỏ (SQLite) trên máy.
- **Agent**: nhận lịch sử, trả về câu trả lời từng chút một. Nó không biết tin đến từ đâu.
- **Sự kiện**: cái loa của lõi. Lõi nói "có chữ mới", trang web đang mở thì nghe và vẽ ra.

Ngoài ra còn **trang web chat**, một ứng dụng riêng chạy trong trình duyệt, và phần **cấu hình** đọc khóa và token.

## 3. Các luồng nghiệp vụ chính

### Chat từ trang web

Bạn gõ câu hỏi và bấm gửi. Kênh web nhận tin rồi đưa cho lõi. Lõi lưu tin vào kho, đưa lịch sử cho agent, và cứ có chữ mới là báo qua phần sự kiện. Bạn thấy câu trả lời hiện dần trên màn hình. Xong thì câu trả lời cũng được lưu, nên tải lại trang vẫn còn.

```mermaid
sequenceDiagram
    participant B as Bạn (trang web)
    participant K as Kênh web
    participant L as Lõi
    participant S as Kho hội thoại
    participant A as Agent

    B->>K: "Mình tên gì?"
    K->>L: phiên main + nội dung
    L->>S: lưu tin của bạn
    L->>A: toàn bộ lịch sử gần đây
    loop từng đoạn chữ
        A-->>L: "Bạn tên..."
        L-->>B: báo chữ mới (qua sự kiện)
    end
    L->>S: lưu câu trả lời
    L-->>B: báo đã xong
```

### Nhắn trên Telegram rồi mở web nói tiếp

Bạn nhắn riêng cho bot trên Telegram. Kênh Telegram thấy đây là tin nhắn riêng của chủ nên dùng khóa của **phiên chính**, đúng phiên mà trang web mở sẵn. Lõi xử lý như mọi tin khác, rồi kênh Telegram gửi câu trả lời về. Mở web lên, bạn thấy cả đoạn vừa chat và hỏi tiếp được ngay.

Chiều ngược lại thì khác: tin bạn gõ trên web không hiện bên Telegram, dù AI vẫn nhớ.

### Gọi bot trong nhóm

Trong nhóm Telegram hoặc kênh Discord, bot im lặng cho tới khi bạn gọi tên nó. Lúc đó kênh tạo khóa riêng cho nhóm ấy, nên chuyện trong nhóm không lẫn với phiên chính hay nhóm khác. Câu trả lời về đúng nhóm, và đúng chủ đề con nếu có.

### Người lạ nhắn cho bot

Ai cũng có thể tìm ra bot. Kênh so ID người gửi với ID của chủ trong cấu hình. Không khớp thì bot chỉ trả lại ID của người đó; lõi và agent không hề được gọi, nên người lạ không đọc được lịch sử và không tốn tiền model của bạn. Lần đầu cài đặt, chính bạn cũng dùng cách này để biết ID của mình.

### Hai tin đến cùng lúc

Nếu hai tin thuộc cùng một phiên, lõi xử lý lần lượt: xong tin trước mới tới tin sau. Nếu thuộc hai phiên khác nhau, chúng chạy song song. Vì vậy một nhóm đang chờ AI trả lời không làm nhóm khác phải đợi.

### AI hoặc mạng gặp lỗi

Gọi AI thất bại thì bạn nhận được một câu báo lỗi, và câu đó không bị lưu vào lịch sử. Trang web mất kết nối thì tự nối lại sau 1 giây rồi tải lại lịch sử. Telegram mất kết nối thì Gateway thử lại sau 5 giây. Một kênh hỏng không kéo các kênh khác hỏng theo.
