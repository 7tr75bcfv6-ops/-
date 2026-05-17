import { Bot, UserRound } from "lucide-react";

import type { ChatCategory, ChatPanelMessage } from "../../hooks/useChat";

interface ChatMessageProps {
  message: ChatPanelMessage;
}

const categoryLabel: Record<ChatCategory, string> = {
  product: "产品",
  price: "价格",
  technical: "技术",
  competitor: "竞品",
  unknown: "待确认"
};

const categoryClass: Record<ChatCategory, string> = {
  product: "border-[#00D4AA]/40 bg-[#00D4AA]/10 text-[#7FFFE4]",
  price: "border-amber-300/40 bg-amber-300/10 text-amber-100",
  technical: "border-sky-300/40 bg-sky-300/10 text-sky-100",
  competitor: "border-violet-300/40 bg-violet-300/10 text-violet-100",
  unknown: "border-slate-400/40 bg-slate-400/10 text-slate-200"
};

export function ChatMessage({ message }: ChatMessageProps) {
  const isUser = message.role === "user";
  const category = message.category ?? "unknown";

  return (
    <article
      className={`message-enter flex gap-3 rounded-md border p-3 shadow-lg shadow-black/10 ${
        isUser
          ? "border-[#00D4AA]/18 bg-[#00D4AA]/8"
          : "border-white/10 bg-white/[0.045]"
      }`}
    >
      <div
        className={`grid h-9 w-9 shrink-0 place-items-center rounded-md ${
          isUser ? "bg-[#00D4AA] text-[#08251F]" : "bg-[#1E3A5F] text-[#00D4AA]"
        }`}
      >
        {isUser ? <UserRound size={18} /> : <Bot size={19} />}
      </div>

      <div className="min-w-0 flex-1">
        <div className="mb-1 flex flex-wrap items-center gap-2">
          <span className="text-sm font-semibold text-slate-100">{isUser ? "客户" : "AI"}</span>
          <span className={`rounded border px-2 py-0.5 text-[11px] font-medium ${categoryClass[category]}`}>
            {categoryLabel[category]}
          </span>
          {typeof message.confidence === "number" && (
            <span className="text-[11px] text-slate-500">置信度 {Math.round(message.confidence * 100)}%</span>
          )}
        </div>
        <p className="whitespace-pre-wrap break-words text-sm leading-6 text-slate-200">
          {message.displayContent}
          {message.typing && <span className="ml-1 inline-block h-4 w-1 translate-y-0.5 animate-pulse bg-[#00D4AA]" />}
        </p>
        {message.references && message.references.length > 0 && (
          <p className="mt-2 truncate text-[11px] text-slate-500">参考：{message.references.slice(0, 3).join("、")}</p>
        )}
      </div>
    </article>
  );
}
