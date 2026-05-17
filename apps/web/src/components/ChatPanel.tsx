import { SendHorizontal } from "lucide-react";
import { FormEvent, useState } from "react";

import { apiClient, RagReference } from "../services/apiClient";
import { useSessionStore } from "../stores/sessionStore";

export function ChatPanel() {
  const [question, setQuestion] = useState("");
  const [references, setReferences] = useState<RagReference[]>([]);
  const [loading, setLoading] = useState(false);
  const { messages, addMessage, updateLastAssistant } = useSessionStore();

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const clean = question.trim();
    if (!clean || loading) return;

    setLoading(true);
    setQuestion("");
    setReferences([]);
    addMessage({ role: "user", content: clean });
    addMessage({ role: "assistant", content: "" });

    try {
      await apiClient.streamChat(clean, updateLastAssistant, setReferences);
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="chat-panel">
      <div className="message-list">
        {messages.map((message, index) => (
          <article className={`message ${message.role}`} key={`${message.role}-${index}`}>
            {message.content || "正在生成回答..."}
          </article>
        ))}
      </div>

      {references.length > 0 && (
        <div className="reference-strip">
          {references.map((reference) => (
            <span key={reference.chunk_id}>{reference.document_title}</span>
          ))}
        </div>
      )}

      <form className="chat-input" onSubmit={submit}>
        <input
          aria-label="售前问题"
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="输入客户问题，例如：离线时还能回答吗？"
          value={question}
        />
        <button type="submit" aria-label="发送问题" disabled={loading}>
          <SendHorizontal size={22} />
        </button>
      </form>
    </section>
  );
}

