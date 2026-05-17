import { create } from "zustand";

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

interface SessionState {
  sessionId: string;
  customerId: string;
  onlineMode: "hybrid" | "offline";
  messages: ChatMessage[];
  setOnlineMode: (mode: "hybrid" | "offline") => void;
  addMessage: (message: ChatMessage) => void;
  updateLastAssistant: (delta: string) => void;
}

export const useSessionStore = create<SessionState>((set) => ({
  sessionId: "demo-session",
  customerId: "demo-customer",
  onlineMode: "hybrid",
  messages: [
    {
      role: "assistant",
      content: "您好，我是智售通数字人助手。可以开始宣讲，也可以直接提问。"
    }
  ],
  setOnlineMode: (mode) => set({ onlineMode: mode }),
  addMessage: (message) => set((state) => ({ messages: [...state.messages, message] })),
  updateLastAssistant: (delta) =>
    set((state) => {
      const messages = [...state.messages];
      const last = messages[messages.length - 1];
      if (last?.role === "assistant") {
        messages[messages.length - 1] = { ...last, content: `${last.content}${delta}` };
      } else {
        messages.push({ role: "assistant", content: delta });
      }
      return { messages };
    })
}));

