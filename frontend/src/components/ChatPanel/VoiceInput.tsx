import { Mic, MicOff } from "lucide-react";
import { useEffect } from "react";

import { useVoiceInput, type VoiceConfig } from "../../hooks/useVoiceInput";

interface VoiceInputProps {
  disabled?: boolean;
  onText: (text: string) => void;
  voiceConfig?: Partial<VoiceConfig>;
}

export function VoiceInput({ disabled = false, onText, voiceConfig }: VoiceInputProps) {
  const voice = useVoiceInput({
    config: {
      ...voiceConfig,
      onResult: (text) => {
        onText(text);
        voiceConfig?.onResult?.(text);
      },
      onError: (error) => {
        voiceConfig?.onError?.(error);
      }
    }
  });
  const { stop } = voice;

  useEffect(() => {
    return () => stop();
  }, [stop]);

  return (
    <button
      className={`relative grid h-11 w-11 place-items-center overflow-hidden rounded-md border transition active:scale-95 disabled:opacity-50 ${
        voice.isListening
          ? "border-[#00D4AA]/60 bg-[#00D4AA]/20 text-[#00D4AA]"
          : "border-white/10 bg-white/[0.04] text-slate-200 hover:border-[#00D4AA]/50 hover:text-[#00D4AA]"
      }`}
      disabled={disabled}
      onClick={voice.toggle}
      title={voice.isListening ? "停止语音输入" : "语音输入"}
      type="button"
    >
      <span className="sr-only">{voice.isListening ? "停止语音输入" : "语音输入"}</span>
      {voice.isListening ? <MicOff size={18} /> : <Mic size={18} />}
      {voice.isListening && (
        <span className="absolute bottom-1 flex h-3 items-end gap-0.5">
          {[0, 1, 2, 3].map((item) => (
            <span
              className="block w-0.5 rounded-full bg-[#00D4AA]"
              key={item}
              style={{
                animation: "voice-wave 640ms ease-in-out infinite",
                animationDelay: `${item * 90}ms`,
                height: `${5 + voice.volume * 10 + item}px`
              }}
            />
          ))}
        </span>
      )}
    </button>
  );
}
