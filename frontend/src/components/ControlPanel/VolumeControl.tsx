import { Volume1, Volume2, VolumeX } from "lucide-react";

interface VolumeControlProps {
  className?: string;
  isMuted: boolean;
  onChange: (value: number) => void;
  onToggleMute: () => void;
  volume: number;
}

export function VolumeControl({
  className = "",
  isMuted,
  onChange,
  onToggleMute,
  volume
}: VolumeControlProps) {
  const effectiveVolume = isMuted ? 0 : volume;
  const VolumeIcon = isMuted || effectiveVolume === 0 ? VolumeX : effectiveVolume < 45 ? Volume1 : Volume2;

  return (
    <div
      className={`flex h-12 items-center gap-2 rounded-md border border-white/10 bg-white/[0.04] px-2 ${className}`}
      aria-label="音量控制"
    >
      <button
        aria-label={isMuted ? "取消静音" : "静音"}
        className="grid h-9 w-9 shrink-0 place-items-center rounded-md text-slate-200 transition hover:bg-white/10 hover:text-[#00D4AA] active:scale-95"
        onClick={onToggleMute}
        title={isMuted ? "取消静音" : "静音"}
        type="button"
      >
        <VolumeIcon size={18} />
      </button>
      <input
        aria-label="音量"
        className="h-2 w-24 cursor-pointer appearance-none rounded-full accent-[#00D4AA]"
        max={100}
        min={0}
        onChange={(event) => onChange(Number(event.target.value))}
        style={{
          background: `linear-gradient(90deg, #00D4AA ${effectiveVolume}%, rgba(255,255,255,0.14) ${effectiveVolume}%)`
        }}
        type="range"
        value={effectiveVolume}
      />
      <span className="hidden w-9 text-right text-xs tabular-nums text-slate-300 xl:block">{effectiveVolume}%</span>
    </div>
  );
}
