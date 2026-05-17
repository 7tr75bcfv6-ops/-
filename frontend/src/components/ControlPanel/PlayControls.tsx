import { ChevronLeft, ChevronRight, Pause, Play } from "lucide-react";

interface PlayControlsProps {
  isPlaying: boolean;
  onNext: () => void;
  onPrevious: () => void;
  onTogglePlay: () => void;
}

export function PlayControls({ isPlaying, onNext, onPrevious, onTogglePlay }: PlayControlsProps) {
  return (
    <div className="flex items-center gap-2" aria-label="播放控制">
      <ControlButton label="上一页" onClick={onPrevious}>
        <ChevronLeft size={22} />
      </ControlButton>
      <ControlButton label={isPlaying ? "暂停" : "播放"} onClick={onTogglePlay} primary>
        {isPlaying ? <Pause size={24} /> : <Play size={24} className="translate-x-0.5" />}
      </ControlButton>
      <ControlButton label="下一页" onClick={onNext}>
        <ChevronRight size={22} />
      </ControlButton>
    </div>
  );
}

function ControlButton({
  children,
  label,
  onClick,
  primary = false
}: {
  children: React.ReactNode;
  label: string;
  onClick: () => void;
  primary?: boolean;
}) {
  return (
    <button
      aria-label={label}
      className={`grid h-12 w-12 shrink-0 place-items-center rounded-md border transition hover:-translate-y-0.5 active:translate-y-0 active:scale-95 ${
        primary
          ? "border-[#00D4AA]/70 bg-[#00D4AA] text-[#07231E] shadow-lg shadow-[#00D4AA]/15 hover:bg-[#35E8C4]"
          : "border-white/10 bg-white/[0.04] text-slate-200 hover:border-[#00D4AA]/50 hover:text-[#00D4AA]"
      }`}
      onClick={onClick}
      title={label}
      type="button"
    >
      {children}
    </button>
  );
}
