export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export interface RagReference {
  chunk_id: string;
  document_title: string;
  score: number;
  preview: string;
}

export interface PresentationState {
  deck_id: string;
  page: number;
  title: string;
  script: string;
  avatar_action: string;
}

export interface InsightResponse {
  customer_id: string;
  pain_points: string[];
  opportunities: string[];
  lead_score: number;
  recommended_actions: string[];
}

export interface MeetingResponse {
  meeting_id: string;
  status: string;
  title: string;
}

export interface MeetingSummary {
  meeting_id: string;
  summary: string;
  action_items: string[];
  risks: string[];
  customer_focus: string[];
}

interface ChatEvent {
  type: "references" | "delta" | "done";
  content: string;
  references: RagReference[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) {
    throw new Error(`API request failed: ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export const apiClient = {
  health: () => request<{ status: string; offline_mode: boolean }>("/health"),

  defaultPresentation: () =>
    request<PresentationState>("/api/v1/presentation/default"),

  setPresentationPage: (deckId: string, page: number) =>
    request<PresentationState>(`/api/v1/presentation/${deckId}/page/${page}`, {
      method: "POST"
    }),

  getInsight: (customerId: string) =>
    request<InsightResponse>(`/api/v1/insights/${customerId}`),

  startMeeting: (title: string, customerId?: string) =>
    request<MeetingResponse>("/api/v1/meeting/start", {
      method: "POST",
      body: JSON.stringify({ title, customer_id: customerId })
    }),

  stopMeeting: (meetingId: string) =>
    request<MeetingResponse>(`/api/v1/meeting/${meetingId}/stop`, {
      method: "POST"
    }),

  summarizeMeeting: (meetingId: string) =>
    request<MeetingSummary>(`/api/v1/meeting/${meetingId}/summary`, {
      method: "POST"
    }),

  uploadDocument: async (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    const response = await fetch(`${API_BASE_URL}/api/v1/kb/documents`, {
      method: "POST",
      body: formData
    });
    if (!response.ok) {
      throw new Error(`Upload failed: ${response.status}`);
    }
    return response.json() as Promise<{ document_id: string; title: string; chunks: number; sync_status: string }>;
  },

  streamChat: async (
    question: string,
    onDelta: (content: string) => void,
    onReferences: (references: RagReference[]) => void
  ) => {
    const response = await fetch(`${API_BASE_URL}/api/v1/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: "demo-session", question, mode: "hybrid" })
    });
    if (!response.body) {
      throw new Error("Streaming response is unavailable");
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split("\n\n");
      buffer = events.pop() ?? "";

      for (const rawEvent of events) {
        const line = rawEvent.split("\n").find((item) => item.startsWith("data: "));
        if (!line) continue;
        const event = JSON.parse(line.replace("data: ", "")) as ChatEvent;
        if (event.type === "references") onReferences(event.references);
        if (event.type === "delta") onDelta(event.content);
      }
    }
  }
};

