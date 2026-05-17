import type { ChatCategory } from "../../hooks/useChat";

interface QuickQuestion {
  label: string;
  question: string;
  category: ChatCategory;
}

interface QuickQuestionsProps {
  questions: QuickQuestion[];
  disabled?: boolean;
  onSelect: (question: string) => void;
}

const colorClass: Record<ChatCategory, string> = {
  product: "hover:border-[#00D4AA]/50 hover:text-[#00D4AA]",
  price: "hover:border-amber-300/50 hover:text-amber-100",
  technical: "hover:border-sky-300/50 hover:text-sky-100",
  competitor: "hover:border-violet-300/50 hover:text-violet-100",
  unknown: "hover:border-slate-300/50 hover:text-slate-100"
};

export function QuickQuestions({ disabled = false, onSelect, questions }: QuickQuestionsProps) {
  return (
    <div className="border-t border-white/10 px-4 py-3">
      <div className="mb-2 flex items-center justify-between">
        <span className="text-xs font-medium text-slate-400">常见问题</span>
        <span className="text-[11px] text-slate-600">点击快速提问</span>
      </div>
      <div className="flex flex-wrap gap-2">
        {questions.map((item) => (
          <button
            className={`h-8 rounded-md border border-white/10 bg-white/[0.04] px-3 text-xs font-medium text-slate-300 transition active:scale-95 disabled:opacity-50 ${colorClass[item.category]}`}
            disabled={disabled}
            key={item.label}
            onClick={() => onSelect(item.question)}
            type="button"
          >
            {item.label}
          </button>
        ))}
      </div>
    </div>
  );
}
