import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { askQuestion } from "../services/api";

export type ChatCategory = "product" | "price" | "technical" | "competitor" | "unknown";
export type ChatRole = "user" | "assistant";

export interface ChatPanelMessage {
  id: string;
  role: ChatRole;
  content: string;
  displayContent: string;
  category?: ChatCategory;
  confidence?: number;
  references?: string[];
  createdAt: string;
  typing?: boolean;
}

const greeting: ChatPanelMessage = {
  id: "welcome",
  role: "assistant",
  content: "您好，我是智售通数字人助手。您可以直接提问，也可以点击下方常见问题快速开始。",
  displayContent: "您好，我是智售通数字人助手。您可以直接提问，也可以点击下方常见问题快速开始。",
  category: "product",
  createdAt: new Date().toISOString()
};

export function useChat(sessionId = "demo-session") {
  const [messages, setMessages] = useState<ChatPanelMessage[]>([greeting]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const typingTimerRef = useRef<number | null>(null);

  const clearTypingTimer = useCallback(() => {
    if (typingTimerRef.current) {
      window.clearInterval(typingTimerRef.current);
      typingTimerRef.current = null;
    }
  }, []);

  useEffect(() => clearTypingTimer, [clearTypingTimer]);

  const appendMessage = useCallback((message: Omit<ChatPanelMessage, "id" | "createdAt" | "displayContent">) => {
    const nextMessage: ChatPanelMessage = {
      ...message,
      id: `msg-${Date.now()}-${Math.random().toString(16).slice(2)}`,
      displayContent: message.typing ? "" : message.content,
      createdAt: new Date().toISOString()
    };
    setMessages((items) => [...items, nextMessage]);
    return nextMessage.id;
  }, []);

  const runTypewriter = useCallback(
    (messageId: string, content: string) => {
      clearTypingTimer();
      let index = 0;
      typingTimerRef.current = window.setInterval(() => {
        index += 2;
        setMessages((items) =>
          items.map((item) =>
            item.id === messageId
              ? {
                  ...item,
                  displayContent: content.slice(0, index),
                  typing: index < content.length
                }
              : item
          )
        );
        if (index >= content.length) {
          clearTypingTimer();
        }
      }, 22);
    },
    [clearTypingTimer]
  );

  const sendQuestion = useCallback(
    async (question: string) => {
      const content = question.trim();
      if (!content || loading) return;

      setLoading(true);
      setInput("");
      appendMessage({
        role: "user",
        content,
        category: classifyQuestion(content)
      });

      const assistantId = appendMessage({
        role: "assistant",
        content: "",
        typing: true
      });

      try {
        const response = await askQuestion(content, sessionId);
        const answer = response.answer || "我已经收到问题，但当前没有生成有效回答。";
        setMessages((items) =>
          items.map((item) =>
            item.id === assistantId
              ? {
                  ...item,
                  content: answer,
                  category: normalizeCategory(response.question_type),
                  confidence: response.confidence,
                  references: response.references,
                  typing: true
                }
              : item
          )
        );
        runTypewriter(assistantId, answer);
      } catch {
        const fallback = "当前后端暂不可用，我先记录这个问题，稍后可由销售或产品同事继续跟进。";
        setMessages((items) =>
          items.map((item) =>
            item.id === assistantId
              ? {
                  ...item,
                  content: fallback,
                  category: "unknown",
                  typing: true
                }
              : item
          )
        );
        runTypewriter(assistantId, fallback);
      } finally {
        setLoading(false);
      }
    },
    [appendMessage, loading, runTypewriter, sessionId]
  );

  const quickQuestions = useMemo(
    () => [
      { label: "价格问题", question: "智售通的价格和报价方式是怎样的？", category: "price" as const },
      { label: "技术架构", question: "智售通的技术架构和私有化部署怎么做？", category: "technical" as const },
      { label: "实施周期", question: "从试点到正式上线一般需要多长时间？", category: "product" as const },
      { label: "数据安全", question: "客户数据安全和权限隔离怎么保障？", category: "technical" as const },
      { label: "竞品对比", question: "和其他数字人售前工具相比优势在哪里？", category: "competitor" as const }
    ],
    []
  );

  return {
    input,
    loading,
    messages,
    quickQuestions,
    sendQuestion,
    setInput
  };
}

function classifyQuestion(question: string): ChatCategory {
  if (/价格|报价|费用|多少钱|预算|合同/.test(question)) return "price";
  if (/架构|接口|部署|安全|私有化|api|API|数据/.test(question)) return "technical";
  if (/竞品|对比|友商|相比|优势/.test(question)) return "competitor";
  if (/功能|能力|实施|周期|怎么用|演示/.test(question)) return "product";
  return "unknown";
}

function normalizeCategory(value?: string): ChatCategory {
  if (value === "product" || value === "price" || value === "technical" || value === "competitor") {
    return value;
  }
  return "unknown";
}
