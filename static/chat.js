const box = document.getElementById("chat-box");
const form = document.getElementById("chat-form");
const input = document.getElementById("chat-input");
const sendBtn = document.getElementById("send-btn");
let history = [];

function renderText(span, text) {
  text.split("**").forEach((part, i) => {
    if (i % 2 === 1) {
      const b = document.createElement("strong");
      b.textContent = part;
      span.appendChild(b);
    } else {
      span.appendChild(document.createTextNode(part));
    }
  });
}
function addBubble(text, who) {
  const div = document.createElement("div");
  div.className = "mb-2 " + (who === "user" ? "text-end" : "");
  const span = document.createElement("span");
  span.className = "d-inline-block px-3 py-2 rounded " +
    (who === "user" ? "bg-primary text-white" : who === "error" ? "bg-warning" : "bg-light border");
  span.style.whiteSpace = "pre-wrap";
  renderText(span, text);
  div.appendChild(span);
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
}

addBubble("Hi! Ask me about our courses, fees or services.", "bot");

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = input.value.trim();
  if (!text) return;

  addBubble(text, "user");
  history.push({ role: "user", content: text });
  input.value = "";
  sendBtn.disabled = true;

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ history: history }),
    });
    const data = await res.json();
    if (data.ok) {
      addBubble(data.reply, "bot");
      history.push({ role: "assistant", content: data.reply });
    } else {
      addBubble(data.reply, "error");
      history.pop();
    }
  } catch (err) {
    addBubble("Network error. Please try again.", "error");
    history.pop();
  }
  sendBtn.disabled = false;
  input.focus();
});
