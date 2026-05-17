import { useCallback, useRef, useState } from "react";

export interface VoiceConfig {
  appId: string;
  apiKey: string;
  apiSecret: string;
  onResult: (text: string) => void;
  onError: (error: Error) => void;
}

interface UseVoiceInputOptions {
  config?: Partial<VoiceConfig>;
  lang?: string;
}

type VoiceStatus = "idle" | "listening" | "connecting" | "error";

interface XunfeiDataMessage {
  code?: number;
  message?: string;
  data?: {
    result?: {
      ws?: Array<{ cw?: Array<{ w?: string }> }>;
      pgs?: string;
      rg?: number[];
    };
  };
}

export function useVoiceInput(options: UseVoiceInputOptions = {}) {
  const [status, setStatus] = useState<VoiceStatus>("idle");
  const [transcript, setTranscript] = useState("");
  const [volume, setVolume] = useState(0);
  const recognitionRef = useRef<SpeechRecognition | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const socketRef = useRef<WebSocket | null>(null);
  const finalTextRef = useRef("");
  const interimTextRef = useRef("");

  const stop = useCallback(() => {
    recognitionRef.current?.stop();
    recognitionRef.current = null;
    processorRef.current?.disconnect();
    processorRef.current = null;
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    if (audioContextRef.current && audioContextRef.current.state !== "closed") {
      void audioContextRef.current.close();
    }
    audioContextRef.current = null;
    if (socketRef.current?.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({ data: { status: 2, audio: "", format: "audio/L16;rate=16000" } }));
    }
    socketRef.current?.close();
    socketRef.current = null;
    setVolume(0);
    setStatus("idle");
  }, []);

  const start = useCallback(async () => {
    const config = options.config;
    finalTextRef.current = "";
    interimTextRef.current = "";
    setTranscript("");

    if (config?.appId && config.apiKey && config.apiSecret) {
      await startXunfei({
        appId: config.appId,
        apiKey: config.apiKey,
        apiSecret: config.apiSecret,
        onResult: (text) => {
          setTranscript(text);
          config.onResult?.(text);
        },
        onError: (error) => {
          setStatus("error");
          config.onError?.(error);
        }
      });
      return;
    }

    const SpeechRecognitionCtor = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognitionCtor) {
      const error = new Error("当前浏览器不支持语音识别，也没有配置讯飞语音参数。");
      setStatus("error");
      config?.onError?.(error);
      return;
    }

    const recognition = new SpeechRecognitionCtor();
    recognition.lang = options.lang ?? "zh-CN";
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.onresult = (event) => {
      let finalText = "";
      let interimText = "";
      for (let index = 0; index < event.results.length; index += 1) {
        const result = event.results[index];
        const text = result[0]?.transcript ?? "";
        if (result.isFinal) finalText += text;
        else interimText += text;
      }
      const merged = `${finalText}${interimText}`.trim();
      setTranscript(merged);
      if (finalText.trim()) {
        options.config?.onResult?.(finalText.trim());
      }
    };
    recognition.onerror = () => {
      setStatus("error");
      options.config?.onError?.(new Error("语音识别失败。"));
    };
    recognition.onend = () => setStatus("idle");
    recognitionRef.current = recognition;
    recognition.start();
    setStatus("listening");
  }, [options]);

  const toggle = useCallback(() => {
    if (status === "listening" || status === "connecting") {
      stop();
      return;
    }
    void start();
  }, [start, status, stop]);

  const startXunfei = async (config: VoiceConfig) => {
    setStatus("connecting");
    const socketUrl = await createXunfeiUrl(config);
    const socket = new WebSocket(socketUrl);
    socketRef.current = socket;

    socket.onopen = async () => {
      setStatus("listening");
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const audioContext = new AudioContext({ sampleRate: 16000 });
      audioContextRef.current = audioContext;
      const source = audioContext.createMediaStreamSource(stream);
      const processor = audioContext.createScriptProcessor(4096, 1, 1);
      processorRef.current = processor;
      let firstFrame = true;

      processor.onaudioprocess = (event) => {
        if (socket.readyState !== WebSocket.OPEN) return;
        const input = event.inputBuffer.getChannelData(0);
        const pcm = floatTo16BitPCM(input);
        setVolume(calculateVolume(input));
        socket.send(
          JSON.stringify({
            common: firstFrame ? { app_id: config.appId } : undefined,
            business: firstFrame
              ? {
                  language: "zh_cn",
                  domain: "iat",
                  accent: "mandarin",
                  vad_eos: 2800,
                  dwa: "wpgs"
                }
              : undefined,
            data: {
              status: firstFrame ? 0 : 1,
              format: "audio/L16;rate=16000",
              encoding: "raw",
              audio: arrayBufferToBase64(pcm.buffer)
            }
          })
        );
        firstFrame = false;
      };

      source.connect(processor);
      processor.connect(audioContext.destination);
    };

    socket.onmessage = (event) => {
      const payload = JSON.parse(event.data) as XunfeiDataMessage;
      if (payload.code && payload.code !== 0) {
        config.onError(new Error(payload.message || "讯飞语音识别失败"));
        return;
      }
      const words = payload.data?.result?.ws
        ?.flatMap((item) => item.cw ?? [])
        .map((item) => item.w ?? "")
        .join("");
      if (!words) return;

      if (payload.data?.result?.pgs === "rpl") {
        interimTextRef.current = words;
      } else {
        finalTextRef.current += words;
      }
      const text = `${finalTextRef.current}${interimTextRef.current}`.trim();
      setTranscript(text);
      config.onResult(text);
    };

    socket.onerror = () => {
      setStatus("error");
      config.onError(new Error("讯飞语音WebSocket连接失败"));
    };
    socket.onclose = () => setStatus("idle");
  };

  return {
    isListening: status === "listening",
    start,
    status,
    stop,
    toggle,
    transcript,
    volume
  };
}

async function createXunfeiUrl(config: Pick<VoiceConfig, "apiKey" | "apiSecret">) {
  const host = "iat-api.xfyun.cn";
  const path = "/v2/iat";
  const date = new Date().toUTCString();
  const signatureOrigin = `host: ${host}\ndate: ${date}\nGET ${path} HTTP/1.1`;
  const signature = await hmacSha256Base64(config.apiSecret, signatureOrigin);
  const authorizationOrigin = `api_key="${config.apiKey}", algorithm="hmac-sha256", headers="host date request-line", signature="${signature}"`;
  return `wss://${host}${path}?authorization=${encodeURIComponent(btoa(authorizationOrigin))}&date=${encodeURIComponent(date)}&host=${host}`;
}

async function hmacSha256Base64(secret: string, message: string) {
  const encoder = new TextEncoder();
  const key = await crypto.subtle.importKey("raw", encoder.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const signature = await crypto.subtle.sign("HMAC", key, encoder.encode(message));
  return arrayBufferToBase64(signature);
}

function floatTo16BitPCM(input: Float32Array) {
  const output = new Int16Array(input.length);
  for (let index = 0; index < input.length; index += 1) {
    const sample = Math.max(-1, Math.min(1, input[index]));
    output[index] = sample < 0 ? sample * 0x8000 : sample * 0x7fff;
  }
  return output;
}

function calculateVolume(input: Float32Array) {
  const sum = input.reduce((value, sample) => value + sample * sample, 0);
  return Math.min(1, Math.sqrt(sum / Math.max(1, input.length)) * 8);
}

function arrayBufferToBase64(buffer: ArrayBuffer) {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  bytes.forEach((byte) => {
    binary += String.fromCharCode(byte);
  });
  return btoa(binary);
}
