interface ProgressBarProps {
  className?: string;
  compact?: boolean;
  currentSlide: number;
  onChange: (value: number) => void;
  progress: number;
  totalSlides: number;
}

export function ProgressBar({
  className = "",
  compact = false,
  currentSlide,
  onChange,
  progress,
  totalSlides
}: ProgressBarProps) {
  const safeProgress = Math.min(100, Math.max(0, progress));
  const progressText = `${currentSlide}/${totalSlides}`;

  if (compact) {
    return (
      <input
        aria-label={`播放进度，当前第${progressText}页`}
        className={`h-1 w-full cursor-pointer appearance-none bg-transparent accent-[#00D4AA] ${className}`}
        max={100}
        min={0}
        onChange={(event) => onChange(Number(event.target.value))}
        style={{
          background: `linear-gradient(90deg, #00D4AA ${safeProgress}%, rgba(255,255,255,0.14) ${safeProgress}%)`
        }}
        title={`进度 ${Math.round(safeProgress)}%`}
        type="range"
        value={safeProgress}
      />
    );
  }

  return (
    <div className={`min-w-0 ${className}`}>
      <div className="mb-1 flex items-center justify-between gap-3 text-xs">
        <span className="font-medium text-slate-300">进度</span>
        <span className="tabular-nums text-slate-400">{progressText}</span>
      </div>
      <input
        aria-label={`播放进度，当前第${progressText}页`}
        className="h-2 w-full cursor-pointer appearance-none rounded-full accent-[#00D4AA]"
        max={100}
        min={0}
        onChange={(event) => onChange(Number(event.target.value))}
        style={{
          background: `linear-gradient(90deg, #00D4AA ${safeProgress}%, rgba(255,255,255,0.14) ${safeProgress}%)`
        }}
        type="range"
        value={safeProgress}
      />
    </div>
  );
}
