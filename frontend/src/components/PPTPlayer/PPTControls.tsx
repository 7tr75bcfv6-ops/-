import {
  ChevronLeft,
  ChevronRight,
  Eraser,
  Expand,
  Highlighter,
  Maximize2,
  Mic,
  MicOff,
  Minus,
  MousePointer2,
  Pause,
  PenLine,
  Play,
  Plus,
  Upload
} from "lucide-react";

import type { AnnotationTool } from "./PPTAnnotation";

interface PPTControlsProps {
  currentIndex: number;
  total: number;
  isPlaying: boolean;
  zoom: number;
  annotationTool: AnnotationTool;
  onFileSelect: (file: File) => void;
  onPrevious: () => void;
  onNext: () => void;
  onTogglePlay: () => void;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onResetZoom: () => void;
  onToggleFullscreen: () => void;
  onSetAnnotationTool: (tool: AnnotationTool) => void;
  onClearAnnotations: () => void;
  voiceListening: boolean;
  onToggleVoice: () => void;
}

export function PPTControls({
  annotationTool,
  currentIndex,
  isPlaying,
  onClearAnnotations,
  onFileSelect,
  onNext,
  onPrevious,
  onResetZoom,
  onSetAnnotationTool,
  onToggleFullscreen,
  onTogglePlay,
  onToggleVoice,
  onZoomIn,
  onZoomOut,
  total,
  voiceListening,
  zoom
}: PPTControlsProps) {
  return (
    <div className="absolute inset-x-4 bottom-4 z-20 flex flex-wrap items-center justify-between gap-3 rounded-md border border-white/10 bg-[#081523]/86 p-3 shadow-xl shadow-black/30 backdrop-blur-md">
      <div className="flex items-center gap-2">
        <label className="grid h-10 w-10 cursor-pointer place-items-center rounded-md border border-white/10 bg-white/[0.04] text-slate-200 transition hover:border-[#00D4AA]/50 hover:text-[#00D4AA]" title="上传PPTX">
          <Upload size={18} />
          <input
            accept=".pptx,application/vnd.openxmlformats-officedocument.presentationml.presentation"
            className="sr-only"
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) onFileSelect(file);
              event.target.value = "";
            }}
            type="file"
          />
        </label>
        <IconButton label="上一页" onClick={onPrevious}>
          <ChevronLeft size={20} />
        </IconButton>
        <IconButton label={isPlaying ? "暂停自动播放" : "自动播放"} onClick={onTogglePlay} primary>
          {isPlaying ? <Pause size={20} /> : <Play size={20} />}
        </IconButton>
        <IconButton label="下一页" onClick={onNext}>
          <ChevronRight size={20} />
        </IconButton>
        <span className="min-w-[64px] text-center text-sm tabular-nums text-slate-200">
          {currentIndex + 1}/{Math.max(total, 1)}
        </span>
      </div>

      <div className="flex items-center gap-2">
        <IconButton label="缩小" onClick={onZoomOut}>
          <Minus size={18} />
        </IconButton>
        <button
          className="h-10 min-w-[64px] rounded-md border border-white/10 bg-white/[0.04] px-3 text-sm tabular-nums text-slate-200 transition hover:border-[#00D4AA]/50"
          onClick={onResetZoom}
          type="button"
        >
          {Math.round(zoom * 100)}%
        </button>
        <IconButton label="放大" onClick={onZoomIn}>
          <Plus size={18} />
        </IconButton>
        <IconButton label="适配窗口" onClick={onResetZoom}>
          <Expand size={18} />
        </IconButton>
        <IconButton label="全屏" onClick={onToggleFullscreen}>
          <Maximize2 size={18} />
        </IconButton>
        <IconButton label={voiceListening ? "关闭语音指令" : "开启语音指令"} onClick={onToggleVoice}>
          {voiceListening ? <MicOff size={18} /> : <Mic size={18} />}
        </IconButton>
      </div>

      <div className="flex items-center gap-2">
        <ToolButton active={annotationTool === "laser"} label="激光笔" onClick={() => onSetAnnotationTool(annotationTool === "laser" ? "none" : "laser")}>
          <MousePointer2 size={18} />
        </ToolButton>
        <ToolButton active={annotationTool === "pen"} label="画笔" onClick={() => onSetAnnotationTool(annotationTool === "pen" ? "none" : "pen")}>
          <PenLine size={18} />
        </ToolButton>
        <ToolButton active={annotationTool === "highlight"} label="重点标注" onClick={() => onSetAnnotationTool(annotationTool === "highlight" ? "none" : "highlight")}>
          <Highlighter size={18} />
        </ToolButton>
        <IconButton label="清除标注" onClick={onClearAnnotations}>
          <Eraser size={18} />
        </IconButton>
      </div>
    </div>
  );
}

function IconButton({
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
      className={`grid h-10 w-10 place-items-center rounded-md border transition active:scale-95 ${
        primary
          ? "border-[#00D4AA]/60 bg-[#00D4AA] text-[#08251F] hover:bg-[#35E8C4]"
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

function ToolButton({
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
      className={`grid h-10 w-10 place-items-center rounded-md border transition active:scale-95 ${
        active
          ? "border-[#00D4AA]/60 bg-[#00D4AA]/20 text-[#00D4AA]"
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
