import { useEffect, useRef, useState } from "react";

const SUGGESTIONS = [
  "Forecast for Dhaka",
  "Will it rain in Sylhet next month?",
  "Typical July rainfall in Khulna",
  "Which place will be coldest?",
  "How accurate is the model?",
];

export default function App() {
  const [messages, setMessages] = useState([
    { role: "bot", text: "Hi! Ask me about next-month climate in Bangladesh. Try one of the suggestions below." },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function send(text) {
    const message = text.trim();
    if (!message || loading) return;
    setMessages((m) => [...m, { role: "user", text: message }]);
    setInput("");
    setLoading(true);
    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message }),
      });
      const data = await res.json();
      setMessages((m) => [...m, { role: "bot", text: data.reply }]);
    } catch {
      setMessages((m) => [...m, { role: "bot", text: "Cannot reach the server. Is the backend running on port 8000?" }]);
    }
    setLoading(false);
  }

  return (
    <div className="app">
      <header>🌾 ChashiBondhu Climate Chatbot</header>

      <div className="chat">
        {messages.map((m, i) => (
          <div key={i} className={`bubble ${m.role}`}>{m.text}</div>
        ))}
        {loading && <div className="bubble bot">Thinking…</div>}
        <div ref={bottomRef} />
      </div>

      <div className="chips">
        {SUGGESTIONS.map((s) => (
          <button key={s} onClick={() => send(s)}>{s}</button>
        ))}
      </div>

      <div className="input-row">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send(input)}
          placeholder="Ask e.g. Forecast for Rajshahi"
        />
        <button onClick={() => send(input)} disabled={loading}>Send</button>
      </div>
    </div>
  );
}
