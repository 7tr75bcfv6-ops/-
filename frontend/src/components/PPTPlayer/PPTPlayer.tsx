import { AudioLines, Loader2, MessageSquareText } from "lucide-react";
import { useEffect } from "react";

import {
  CONTROL_PANEL_EVENT,
  type ControlPanelCommand
} from "../../hooks/useControlPanel";
import { usePPTPlayer } from "../../hooks/usePPTPlayer";
import type { PPTPresentation } from "../../services/pptParser";
import { PPTControls } from "./PPTControls";
import { PPTSlide } from "./PPTSlide";

interface PPTPlayerProps {
  initialPresentation?: PPTPresentation;
  officeEmbedUrl?: string;
  className?: string;
  onAudioElement?: (element: HTMLAudioElement | null) => void;
  onPresentationChange?: (presentation: PPTPresentation) => void;
  onSpeakingChange?: (speaking: boolean) => void;
  onSlideChange?: (index: number) => void;
}

export function PPTPlayer({
  className = "",
  initialPresentation,
  officeEmbedUrl,
  onAudioElement,
  onPresentationChange,
  onSpeakingChange,
  onSlideChange
}: PPTPlayerProps) {
  const player = usePPTPlayer({ initialPresentation, onAudioElement, onSpeakingChange, onSlideChange });

  useEffect(() => {
    onPresentationChange?.(player.presentation);
  }, [onPresentationChange, player.presentation]);

  useEffect(() => {
    const handleControlCommand = (event: Event) => {
      const command = (event as CustomEvent<ControlPanelCommand>).detail;
      if (!command) return;

      if (command.type === "previous") player.previousSlide();
      if (command.type === "next") player.nextSlide();
      if (command.type === "togglePlay") player.togglePlay();
      if (command.type === "setPlaying") player.setIsPlaying(command.playing);
      if (command.type === "goToSlide") player.goToSlide(command.slideIndex);
    };

    window.addEventListener(CONTROL_PANEL_EVENT, handleControlCommand);
    return () => window.removeEventListener(CONTROL_PANEL_EVENT, handleControlCommand);
  }, [player]);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.defaultPrevented) return;
      const target = event.target as HTMLElement | null;
      const tagName = target?.tagName;
      if (target?.isContentEditable || tagName === "INPUT" || tagName === "TEXTAREA" || tagName === "SELECT") {
        return;
      }
      if (event.key === "+" || event.key === "=") player.zoomIn();
      if (event.key === "-") player.zoomOut();
      if (event.key.toLowerCase() === "f") void player.toggleFullscreen();
      if (event.key.toLowerCase() === "l") player.setAnnotationTool("laser");
      if (event.key.toLowerCase() === "h") player.setAnnotationTool("highlight");
      if (event.key === "Escape") player.setAnnotationTool("none");
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [player]);

  const slide = player.currentSlide;

  return (
    <section
      className={`relative h-full min-h-0 overflow-hidden rounded-md border border-white/10 bg-[#050C14] ${className}`}
      onPointerCancel={player.handlePointerUp}
      onPointerDown={player.handlePointerDown}
      onPointerMove={player.handlePointerMove}
      onPointerUp={player.handlePointerUp}
      ref={player.containerRef}
    >
      {officeEmbedUrl ? (
        <iframe
          className="h-full w-full bg-white"
          src={officeEmbedUrl}
          title="Office Online PPT"
        />
      ) : slide ? (
        <PPTSlide
          annotationEnabled={player.annotationEnabled}
          annotationTool={player.annotationTool}
          annotations={player.annotations}
          laserPoint={player.laserPoint}
          onLaserMove={player.setLaserPoint}
          onStrokeComplete={player.addAnnotation}
          slide={slide}
          zoom={player.zoom}
        />
      ) : (
        <div className="grid h-full place-items-center text-slate-400">暂无可播放的幻灯片</div>
      )}

      <div className="absolute left-4 top-4 z-20 flex max-w-[calc(100%-2rem)] flex-wrap items-center gap-2 rounded-md border border-white/10 bg-[#081523]/82 px-3 py-2 text-xs text-slate-300 backdrop-blur-md">
        <AudioLines size={15} className={player.isPlaying ? "text-[#00D4AA]" : "text-slate-500"} />
        <span className="truncate font-medium text-slate-100">{player.presentation.title}</span>
        <span className="hidden text-slate-500 sm:inline">
          {player.speechMode === "backend" ? "讯飞语音" : player.speechMode === "browser" ? "浏览器语音" : "自动讲解"} {slide?.duration ?? 0}s
        </span>
        {player.loading && <Loader2 size={15} className="animate-spin text-[#00D4AA]" />}
        {player.error && <span className="text-amber-200">{player.error}</span>}
      </div>

      {slide?.notes && (
        <div className="absolute right-4 top-4 z-20 hidden max-w-sm rounded-md border border-white/10 bg-[#081523]/82 px-3 py-2 text-xs leading-5 text-slate-300 backdrop-blur-md xl:block">
          <div className="mb-1 flex items-center gap-2 text-[#00D4AA]">
            <MessageSquareText size={14} />
            讲者备注
          </div>
          <p className="line-clamp-3">{slide.notes}</p>
        </div>
      )}

      <PPTControls
        annotationTool={player.annotationTool}
        currentIndex={player.currentIndex}
        isPlaying={player.isPlaying}
        onClearAnnotations={() => player.clearAnnotations(true)}
        onFileSelect={player.loadFile}
        onNext={player.nextSlide}
        onPrevious={player.previousSlide}
        onResetZoom={player.resetZoom}
        onSetAnnotationTool={player.setAnnotationTool}
        onToggleFullscreen={() => void player.toggleFullscreen()}
        onTogglePlay={player.togglePlay}
        onToggleVoice={player.voiceListening ? player.stopVoiceControl : player.startVoiceControl}
        onZoomIn={player.zoomIn}
        onZoomOut={player.zoomOut}
        total={player.presentation.slides.length}
        voiceListening={player.voiceListening}
        zoom={player.zoom}
      />
    </section>
  );
}
