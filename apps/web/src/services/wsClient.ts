export const WS_BASE_URL = import.meta.env.VITE_WS_BASE_URL ?? "ws://localhost:8000";

export function connectSession(sessionId: string, onMessage: (payload: unknown) => void): WebSocket {
  const socket = new WebSocket(`${WS_BASE_URL}/api/v1/session/${sessionId}`);
  socket.addEventListener("message", (event) => onMessage(JSON.parse(event.data)));
  return socket;
}

