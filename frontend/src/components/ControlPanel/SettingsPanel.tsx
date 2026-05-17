import { Keyboard, RotateCcw, SlidersHorizontal, Volume2, X } from "lucide-react";

import type { AppMode, AvatarPreset, AvatarPresetId } from "../../stores/useAppStore";

interface SettingsPanelProps {
  avatarPresetId: AvatarPresetId;
  avatarPresets: AvatarPreset[];
  isMuted: boolean;
  mode: AppMode;
  onAvatarPresetChange: (presetId: AvatarPresetId) => void;
  onClose: () => void;
  onModeChange: (mode: AppMode) => void;
  onReset: () => void;
  onSpeechRateChange: (value: number) => void;
  onToggleMute: () => void;
  onVolumeChange: (value: number) => void;
  open: boolean;
  speechRate: number;
  volume: number;
}

export function SettingsPanel({
  avatarPresetId,
  avatarPresets,
  isMuted,
  mode,
  onAvatarPresetChange,
  onClose,
  onModeChange,
  onReset,
  onSpeechRateChange,
  onToggleMute,
  onVolumeChange,
  open,
  speechRate,
  volume
}: SettingsPanelProps) {
  if (!open) return null;

  const effectiveVolume = isMuted ? 0 : volume;

  return (
    <aside
      aria-label="设置面板"
      className="fixed bottom-24 right-4 z-40 w-[min(380px,calc(100vw-2rem))] rounded-md border border-white/10 bg-[#081523]/95 p-4 text-slate-100 shadow-2xl shadow-black/40 backdrop-blur-xl"
    >
      <div className="mb-4 flex items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-2">
          <SlidersHorizontal size={18} className="text-[#00D4AA]" />
          <h2 className="truncate text-sm font-semibold">控制设置</h2>
        </div>
        <button
          aria-label="关闭设置"
          className="grid h-9 w-9 place-items-center rounded-md text-slate-300 transition hover:bg-white/10 hover:text-white"
          onClick={onClose}
          title="关闭设置"
          type="button"
        >
          <X size={18} />
        </button>
      </div>

      <div className="space-y-4">
        <section>
          <div className="mb-2 flex items-center justify-between text-xs text-slate-400">
            <span>默认模式</span>
            <span>{mode === "presentation" ? "宣讲模式" : "问答模式"}</span>
          </div>
          <div className="grid grid-cols-2 gap-2 rounded-md border border-white/10 bg-white/[0.04] p-1">
            <ModeButton active={mode === "presentation"} onClick={() => onModeChange("presentation")}>
              宣讲模式
            </ModeButton>
            <ModeButton active={mode === "qa"} onClick={() => onModeChange("qa")}>
              问答模式
            </ModeButton>
          </div>
        </section>

        <section>
          <div className="mb-2 flex items-center justify-between text-xs text-slate-400">
            <span>数字人形象</span>
            <span>{avatarPresets.find((preset) => preset.id === avatarPresetId)?.name ?? "商务顾问"}</span>
          </div>
          <div className="grid gap-2 sm:grid-cols-3">
            {avatarPresets.map((preset) => (
              <button
                aria-label={`选择${preset.name}`}
                className={`min-h-[74px] rounded-md border p-3 text-left transition active:scale-[0.98] ${
                  avatarPresetId === preset.id
                    ? "border-[#00D4AA]/70 bg-[#00D4AA]/14 text-white"
                    : "border-white/10 bg-white/[0.04] text-slate-300 hover:border-[#00D4AA]/45 hover:text-white"
                }`}
                key={preset.id}
                onClick={() => onAvatarPresetChange(preset.id)}
                type="button"
              >
                <span className="block truncate text-sm font-semibold">{preset.name}</span>
                <span className="mt-1 line-clamp-2 block text-xs leading-5 text-slate-400">{preset.scene}</span>
              </button>
            ))}
          </div>
        </section>

        <section>
          <div className="mb-2 flex items-center justify-between text-xs text-slate-400">
            <span>音量</span>
            <span className="tabular-nums">{effectiveVolume}%</span>
          </div>
          <div className="flex items-center gap-2">
            <button
              aria-label={isMuted ? "取消静音" : "静音"}
              className="grid h-10 w-10 shrink-0 place-items-center rounded-md border border-white/10 bg-white/[0.04] text-slate-200 transition hover:border-[#00D4AA]/50 hover:text-[#00D4AA]"
              onClick={onToggleMute}
              title={isMuted ? "取消静音" : "静音"}
              type="button"
            >
              <Volume2 size={18} />
            </button>
            <input
              aria-label="设置音量"
              className="h-2 w-full cursor-pointer appearance-none rounded-full accent-[#00D4AA]"
              max={100}
              min={0}
              onChange={(event) => onVolumeChange(Number(event.target.value))}
              style={{
                background: `linear-gradient(90deg, #00D4AA ${effectiveVolume}%, rgba(255,255,255,0.14) ${effectiveVolume}%)`
              }}
              type="range"
              value={effectiveVolume}
            />
          </div>
        </section>

        <section>
          <div className="mb-2 flex items-center justify-between text-xs text-slate-400">
            <span>语速</span>
            <span className="tabular-nums">{speechRate.toFixed(1)}x</span>
          </div>
          <input
            aria-label="设置语速"
            className="h-2 w-full cursor-pointer appearance-none rounded-full accent-[#00D4AA]"
            max={1.6}
            min={0.6}
            onChange={(event) => onSpeechRateChange(Number(event.target.value))}
            step={0.1}
            style={{
              background: `linear-gradient(90deg, #00D4AA ${((speechRate - 0.6) / 1) * 100}%, rgba(255,255,255,0.14) ${((speechRate - 0.6) / 1) * 100}%)`
            }}
            type="range"
            value={speechRate}
          />
        </section>

        <section className="rounded-md border border-white/10 bg-white/[0.04] p-3">
          <div className="mb-2 flex items-center gap-2 text-xs font-medium text-slate-300">
            <Keyboard size={15} className="text-[#00D4AA]" />
            快捷键
          </div>
          <div className="grid grid-cols-2 gap-2 text-xs text-slate-400">
            <Shortcut label="空格" value="播放/暂停" />
            <Shortcut label="← / →" value="翻页" />
            <Shortcut label="P / Q" value="宣讲/问答" />
            <Shortcut label="M" value="切换模式" />
          </div>
        </section>
      </div>

      <div className="mt-4 flex justify-end">
        <button
          className="inline-flex h-10 items-center justify-center gap-2 rounded-md border border-white/10 bg-white/[0.04] px-3 text-sm font-medium text-slate-200 transition hover:border-[#00D4AA]/50 hover:text-[#00D4AA] active:scale-95"
          onClick={onReset}
          type="button"
        >
          <RotateCcw size={16} />
          恢复默认
        </button>
      </div>
    </aside>
  );
}

function ModeButton({
  active,
  children,
  onClick
}: {
  active: boolean;
  children: React.ReactNode;
  onClick: () => void;
}) {
  return (
    <button
      className={`h-10 rounded px-3 text-sm font-semibold transition active:scale-95 ${
        active ? "bg-[#00D4AA] text-[#06231D]" : "text-slate-300 hover:bg-white/10 hover:text-white"
      }`}
      onClick={onClick}
      type="button"
    >
      {children}
    </button>
  );
}

function Shortcut({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <kbd className="rounded border border-white/10 bg-[#0D1B2A] px-2 py-1 font-mono text-[11px] text-slate-200">
        {label}
      </kbd>
      <span>{value}</span>
    </div>
  );
}
