let sessionId = null;

const log = document.getElementById("log");
const form = document.getElementById("form");
const meta = document.getElementById("meta");

function addBubble(role, text) {
  const div = document.createElement("div");
  div.className = `bubble ${role}`;
  div.textContent = text;
  log.appendChild(div);
  log.scrollTop = log.scrollHeight;
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const message = document.getElementById("message").value.trim();
  const method = document.getElementById("method").value;
  if (!message) return;
  addBubble("user", message);
  document.getElementById("message").value = "";

  const res = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, message, method }),
  });
  if (!res.ok) {
    addBubble("assistant", "服务暂时不可用，请稍后重试或直接就医。");
    return;
  }
  const data = await res.json();
  sessionId = data.session_id;
  addBubble("assistant", data.assistant_message);
  if (data.decision) {
    const d = data.decision;
    meta.textContent = `紧急度: ${d.urgency} · 危险信号: ${(d.red_flags || []).map(x => x.flag_id).join(", ") || "无"} · 方法: ${d.method}`;
  }
});

addBubble(
  "assistant",
  "您好，我是 Arbor Anamnesis 预问诊助手。请用自己的话描述不适。这不是诊断；出现胸痛、严重气促、肢体无力等危险信号请立即急救/急诊。"
);