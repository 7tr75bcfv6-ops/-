import {
  Hand,
  MessageSquareText,
  Presentation,
  RotateCcw,
  Settings,
  SlidersHorizontal
} from "lucide-react";

import { useControlPanel } from "../../hooks/useControlPanel";
import { PlayControls } from "./PlayControls";
import { ProgressBar } from "./ProgressBar";
import { SettingsPanel } from "./SettingsPanel";
import { VolumeControl } from "./VolumeControl";

interface ControlPanelProps {
  className?: string;
}

export function ControlPanel({ className = "" }: ControlPanelProps) {
  const control = useControlPanel();

  return (
    <footer
      className={`relative flex h-20 items-center gap-3 border-t border-white/10 bg-[#10243A]/95 px-3 shadow-[0_-1px_0_rgba(255,255,255,0.04)] backdrop-blur md:px-6 ${className}`}
    >
      <ProgressBar
        className="absolute inset-x-0 top-0 rounded-none"
        compact
        currentSlide={control.currentSlide}
        onChange={control.seekToProgress}
        progress={control.progress}
        totalSlides={control.totalSlides}
      />

      <PlayControls
        isPlaying={control.isPlaying}
        onNext={control.goNext}
        onPrevious={control.goPrevious}
        onTogglePlay={control.togglePlayback}
      />

      <div className="hidden min-w-[180px] flex-1 md:block">
        <ProgressBar
          currentSlide={control.currentSlide}
          onChange={control.seekToProgress}
          progress={control.progress}
          totalSlides={control.totalSlides}
        />
      </div>

      <div className="ml-auto flex min-w-0 items-center justify-end gap-2">
        <VolumeControl
          className="hidden lg:flex"
          isMuted={control.isMuted}
          onChange={control.changeVolume}
          onToggleMute={control.toggleMute}
          volume={control.volume}
        />

        <div className="hidden h-12 items-center gap-2 rounded-md border border-white/10 bg-white/[0.04] px-3 xl:flex">
          <SlidersHorizontal size={17} className="text-slate-300" />
          <input
            aria-label="语速"
            className="h-2 w-24 cursor-pointer appearance-none rounded-full accent-[#00D4AA]"
            max={1.6}
            min={0.6}
            onChange={(event) => control.changeSpeechRate(Number(event.target.value))}
            step={0.1}
            style={{
              background: `linear-gradient(90deg, #00D4AA ${((control.speechRate - 0.6) / 1) * 100}%, rgba(255,255,255,0.14) ${((control.speechRate - 0.6) / 1) * 100}%)`
            }}
            type="range"
            value={control.speechRate}
          />
          <span className="w-10 text-right text-xs tabular-nums text-slate-200">
            {control.speechRate.toFixed(1)}x
          </span>
        </div>

        <div className="hidden h-12 grid-cols-2 rounded-md border border-white/10 bg-white/[0.04] p-1 sm:grid">
          <ModeButton
            active={control.mode === "presentation"}
            label="宣讲模式"
            onClick={() => control.changeMode("presentation")}
          >
            <Presentation size={16} />
            <span className="hidden sm:inline">宣讲</span>
          </ModeButton>
          <ModeButton active={control.mode === "qa"} label="问答模式" onClick={() => control.changeMode("qa")}>
            <MessageSquareText size={16} />
            <span className="hidden sm:inline">问答</span>
          </ModeButton>
        </div>

        <button
          aria-label={control.takeoverActive ? "恢复AI" : "紧急接管"}
          className={`inline-flex h-12 min-w-12 items-center justify-center gap-2 rounded-md px-3 text-sm font-semibold shadow-lg transition active:scale-95 sm:min-w-[112px] ${
            control.takeoverActive
              ? "bg-slate-100 text-[#0D1B2A] hover:bg-white"
              : "bg-rose-500 text-white hover:bg-rose-400"
          }`}
          onClick={control.requestTakeover}
          type="button"
        >
          {control.takeoverActive ? <RotateCcw size={18} /> : <Hand size={18} />}
          <span className="hidden sm:inline">{control.takeoverActive ? "恢复AI" : "紧急接管"}</span>
        </button>

        <button
          aria-label="打开设置"
          className={`grid h-12 w-12 place-items-center rounded-md border transition active:scale-95 ${
            control.settingsOpen
              ? "border-[#00D4AA]/60 bg-[#00D4AA]/15 text-[#00D4AA]"
              : "border-white/10 bg-white/[0.04] text-slate-200 hover:border-[#00D4AA]/50 hover:text-[#00D4AA]"
          }`}
          onClick={() => control.setSettingsOpen(!control.settingsOpen)}
          title="设置"
          type="button"
        >
          <Settings size={19} />
        </button>
      </div>

      {control.takeoverConfirmOpen && (
        <div
          aria-label="确认紧急接管"
          className="fixed bottom-24 right-4 z-50 w-[min(340px,calc(100vw-2rem))] rounded-md border border-rose-300/30 bg-[#081523]/96 p-4 text-slate-100 shadow-2xl shadow-black/40 backdrop-blur-xl"
          role="dialog"
        >
          <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-rose-100">
            <Hand size={18} className="text-rose-300" />
            确认紧急接管？
          </div>
          <p className="text-sm leading-6 text-slate-300">
            接管后会暂停AI宣讲，并将当前状态切换为人工接管。
          </p>
          <div className="mt-4 flex justify-end gap-2">
            <button
              className="h-10 rounded-md border border-white/10 bg-white/[0.04] px-4 text-sm font-medium text-slate-200 transition hover:bg-white/10"
              onClick={control.cancelTakeover}
              type="button"
            >
              取消
            </button>
            <button
              className="h-10 rounded-md bg-rose-500 px-4 text-sm font-semibold text-white transition hover:bg-rose-400 active:scale-95"
              onClick={control.confirmTakeover}
              type="button"
            >
              确认接管
            </button>
          </div>
        </div>
      )}

      <SettingsPanel
        avatarPresetId={control.avatarPresetId}
        avatarPresets={control.avatarPresets}
        isMuted={control.isMuted}
        mode={control.mode}
        onAvatarPresetChange={control.changeAvatarPreset}
        onClose={() => control.setSettingsOpen(false)}
        onModeChange={control.changeMode}
        onReset={control.resetSettings}
        onSpeechRateChange={control.changeSpeechRate}
        onToggleMute={control.toggleMute}
        onVolumeChange={control.changeVolume}
        open={control.settingsOpen}
        speechRate={control.speechRate}
        volume={control.volume}
      />
    </footer>
  );
}

function ModeButton({
  active,
  children,
  label,
  onClick
}: {
  active: boolean;
  children: React.ReactNode;
  label: string;
  onClick: () => void;
}) {
  return (
    <button
      aria-label={label}
      className={`inline-flex min-w-11 items-center justify-center gap-1 rounded px-2 text-sm font-medium transition active:scale-95 sm:min-w-16 sm:px-3 ${
        active ? "bg-[#00D4AA] text-[#08251F]" : "text-slate-300 hover:text-white"
      }`}
      onClick={onClick}
      type="button"
    >
      {children}
    </button>
  );
}
