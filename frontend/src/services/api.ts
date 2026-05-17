import type {
  ChatResponse,
  HealthResponse,
  PresentationUploadResponse,
  SpeechSynthesisResponse
} from "../types";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {})
    },
    ...init
  });

  if (!response.ok) {
    throw new Error(`Request failed: ${response.status}`);
  }

  return response.json() as Promise<T>;
}

async function requestForm<T>(path: string, formData: FormData): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    body: formData
  });

  if (!response.ok) {
    const detail = await response.json().catch(() => undefined);
    throw new Error(detail?.detail || `Request failed: ${response.status}`);
  }

  return response.json() as Promise<T>;
}

export function resolveAssetUrl(url?: string) {
  if (!url) return "";
  if (/^(https?:)?\/\//.test(url) || url.startsWith("data:") || url.startsWith("blob:")) return url;
  return `${API_BASE_URL}${url}`;
}

export function getHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/health");
}

export function askQuestion(question: string, sessionId = "demo-session"): Promise<ChatResponse> {
  return request<ChatResponse>("/api/v1/chat", {
    method: "POST",
    body: JSON.stringify({ question, session_id: sessionId })
  });
}

export function uploadPresentation(file: File): Promise<PresentationUploadResponse> {
  const formData = new FormData();
  formData.append("file", file);
  return requestForm<PresentationUploadResponse>("/api/v1/presentation/upload", formData);
}

export function synthesizeSpeech(
  text: string,
  options: { rate?: number; volume?: number; voice?: string } = {}
): Promise<SpeechSynthesisResponse> {
  return request<SpeechSynthesisResponse>("/api/v1/voice/synthesize", {
    method: "POST",
    body: JSON.stringify({
      text,
      rate: options.rate ?? 1,
      volume: options.volume ?? 72,
      voice: options.voice ?? "xiaoyan"
    })
  });
}
