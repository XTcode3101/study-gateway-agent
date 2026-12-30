// WEB CHAT: tự nối vào Gateway, gửi tin lên và vẽ lại theo sự kiện Gateway báo về.
const GATEWAY = "ws://127.0.0.1:4031"
const LABELS = { telegram: "Telegram · ", discord: "Discord · " }
const $ = id => document.getElementById(id)

let ws
let session = "main"      // phiên đang mở
let sessions = []         // danh sách phiên ở cột trái
let live = null           // bong bóng câu trả lời đang hiện dần
const busy = new Set()    // các phiên đang chờ trả lời

const online = () => ws?.readyState === WebSocket.OPEN
const send = message => ws.send(JSON.stringify(message))

// ---------- Kết nối ----------
function connect() {
  ws = new WebSocket(GATEWAY)
  ws.onopen = () => {
    busy.clear()
    send({ type: "sessions" })
    openSession(session)
  }
  ws.onclose = () => {
    draw()
    setTimeout(connect, 1000)   // đứt thì tự nối lại, rồi tải lại lịch sử
  }
  ws.onmessage = e => onEvent(JSON.parse(e.data))
}

// ---------- Sự kiện từ Gateway ----------
function onEvent(event) {
  const here = event.session === session   // sự kiện của phiên đang mở?

  if (event.type === "sessions") sessions = event.items

  if (event.type === "history" && here) {
    $("log").replaceChildren()
    live = null
    for (const [role, text] of event.items) addBubble(role, text)
  }

  if (event.type === "user") {
    busy.add(event.session)
    if (here) {
      addBubble("user", event.text)
      live = { bubble: addBubble("assistant", "…"), text: "" }
    }
  }

  if (event.type === "delta" && here) {
    // Mở phiên khi câu trả lời đang chạy dở: chỉ hiện "…", chờ bản đầy đủ ở "done".
    live ??= { bubble: addBubble("assistant", "…"), text: null }
    if (live.text === null) return
    live.text += event.text
    live.bubble.textContent = live.text
    scrollDown()
    return
  }

  if (event.type === "done") {
    busy.delete(event.session)
    if (here) {
      const bubble = live?.bubble ?? addBubble("assistant", "")
      bubble.textContent = event.text   // chốt bằng bản đầy đủ
      live = null
    }
  }
  draw()
}

// ---------- Vẽ giao diện ----------
function addBubble(role, text) {
  const row = document.createElement("div")
  const bubble = document.createElement("span")
  row.className = role
  bubble.textContent = text   // textContent: không chạy HTML lạ trong tin nhắn
  row.append(bubble)
  $("log").append(row)
  scrollDown()
  return bubble
}

function scrollDown() {
  $("log").scrollTop = $("log").scrollHeight
}

function draw() {
  $("status").textContent = online() ? `Phiên: ${session}` : "Chưa nối được Gateway, đang thử lại…"
  $("send").disabled = !online() || busy.has(session)

  const rows = [{ session: "main", title: "Phiên chính" }, ...sessions.filter(s => s.session !== "main")]
  $("list").replaceChildren(...rows.map(row => {
    const button = document.createElement("button")
    button.textContent = (LABELS[row.session.split(":")[0]] ?? "") + row.title
    button.className = row.session === session ? "active" : ""
    button.onclick = () => openSession(row.session)
    return button
  }))
}

function openSession(key) {
  session = key
  live = null
  $("log").replaceChildren()
  draw()
  if (online()) send({ type: "history", session })
  $("input").focus()
}

// ---------- Thao tác của người dùng ----------
$("new").onclick = () => openSession("web:" + crypto.randomUUID())

$("form").onsubmit = e => {
  e.preventDefault()
  const text = $("input").value.trim()
  if (!text || $("send").disabled) return
  busy.add(session)
  draw()
  send({ type: "chat", session, text })
  $("input").value = ""
}

$("input").onkeydown = e => {
  // isComposing: đang gõ dở chữ có dấu thì chưa gửi
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    $("form").requestSubmit()
  }
}

draw()      // khóa nút gửi cho tới khi nối xong
connect()
