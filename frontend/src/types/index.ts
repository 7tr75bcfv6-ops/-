export type ChatRole = "user" | "assistant";

export type OnlineMode = "online" | "offline";

export interface ChatMessage {
  role: ChatRole;
  content: string;
}

export interface HealthResponse {
  status: string;
  service: string;
  mode: string;
  redis_url: string;
}

export interface ChatResponse {
  answer: string;
  references: string[];
  session_id?: string;
  mode: string;
  question_type?: string;
  confidence?: number;
  confidence_threshold?: number;
  strategy?: string;
  redirect?: string | null;
  suggested_actions?: string[];
}

export interface PresentationSlide {
  id: string;
  index: number;
  image_url?: string;
  imageUrl?: string;
  notes: string;
  duration: number;
  keywords: string[];
}

export interface PresentationUploadResponse {
  deck_id: string;
  title: string;
  original_url: string;
  pdf_url: string;
  slides: PresentationSlide[];
  total_slides: number;
  status: string;
}

export interface SpeechSynthesisResponse {
  mode: "xunfei_tts" | "offline_text" | string;
  subtitle: string;
  audio_url: string;
}
