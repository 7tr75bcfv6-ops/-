import { MessageSquareText, SendHorizontal, X } from "lucide-react";
import { FormEvent, useEffect, useRef } from "react";

import { useChat } from "../../hooks/useChat";
import type { VoiceConfig } from "../../hooks/useVoiceInput";
import { ChatMessage } from "./ChatMessage";
import { QuickQuestions } from "./QuickQuestions";
import { VoiceInput } from "./VoiceInput";

interface ChatPanelProps {
  className?: string;
  onClose?: () => void;
  sessionId?: string;
  voiceConfig?: Partial<VoiceConfig>;
}

export function ChatPanel({ className = "", onClose, sessionId = "demo-session", voiceConfig }: ChatPanelProps) {
  const { input, loading, messages, quickQuestions, sendQuestion, setInput } = useChat(sessionId);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    void sendQuestion(input);
  };

  return (
    <aside
      className={`flex h-full min-h-[420px] w-full max-w-[420px] flex-col overflow-hidden rounded-md border border-white/10 bg-[#081523]/92 text-slate-100 shadow-2xl shadow-black/45 backdrop-blur-md ${className}`}
    >
      <header className="flex h-14 items-center justify-between border-b border-white/10 px-4">
        <div className="flex min-w-0 items-center gap-2">
          <div className="grid h-9 w-9 place-items-center rounded-md bg-[#1E3A5F] text-[#00D4AA]">
            <MessageSquareText size={18} />
          </div>
          <div className="min-w-0">
            <h2 className="truncate text-sm font-semibold text-white">实时问答</h2>
            <p className="truncate text-xs text-slate-500">语音识别 · 知识库增强 · 置信度标签</p>
          </div>
        </div>
        {onClose && (
          <button
            aria-label="关闭问答面板"
            className="grid h-9 w-9 place-items-center rounded-md border border-white/10 bg-white/[0.04] text-slate-300 transition hover:border-[#00D4AA]/50 hover:text-[#00D4AA]"
            onClick={onClose}
            type="button"
          >
            <X size={17} />
          </button>
        )}
      </header>

      <div className="min-h-0 flex-1 space-y-3 overflow-y-auto p-4" ref={scrollRef}>
        {messages.map((message) => (
          <ChatMessage key={message.id} message={message} />
        ))}
      </div>

      <QuickQuestions disabled={loading} onSelect={(question) => void sendQuestion(question)} questions={quickQuestions} />

      <form className="border-t border-white/10 p-4" onSubmit={submit}>
        <div className="grid grid-cols-[44px_minmax(0,1fr)_44px] gap-2">
          <VoiceInput
            disabled={loading}
            onText={(text) => setInput(text)}
            voiceConfig={{
              appId: import.meta.env.VITE_XFYUN_APP_ID,
              apiKey: import.meta.env.VITE_XFYUN_API_KEY,
              apiSecret: import.meta.env.VITE_XFYUN_API_SECRET,
              ...voiceConfig
            }}
          />
          <input
            className="h-11 min-w-0 rounded-md border border-white/10 bg-white/[0.04] px-3 text-sm text-slate-100 outline-none transition placeholder:text-slate-600 focus:border-[#00D4AA]/60"
            onChange={(event) => setInput(event.target.value)}
            placeholder="输入客户问题，或点击麦克风语音识别"
            value={input}
          />
          <button
            aria-label="发送"
            className="grid h-11 w-11 place-items-center rounded-md bg-[#00D4AA] text-[#08251F] transition hover:bg-[#35E8C4] active:scale-95 disabled:opacity-50"
            disabled={loading || !input.trim()}
            type="submit"
          >
            <SendHorizontal size={18} />
          </button>
        </div>
      </form>
    </aside>
  );
}
