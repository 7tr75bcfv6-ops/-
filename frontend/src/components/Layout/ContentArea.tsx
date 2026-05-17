import { useCallback, useState } from "react";

import { AvatarView } from "../Avatar/AvatarView";
import type { AvatarMotionState } from "../Avatar/AvatarState";
import { mapAppStatusToAvatarState } from "../Avatar/AvatarState";
import { ChatPanel } from "../ChatPanel/ChatPanel";
import { PPTPlayer } from "../PPTPlayer/PPTPlayer";
import { useAppStore } from "../../stores/useAppStore";

export function ContentArea() {
  const {
    avatarPresetId,
    avatarPresets,
    currentStatus,
    isPlaying,
    mode,
    setCurrentSlide,
    setMode,
    setSlideTotal,
    takeoverActive
  } = useAppStore();
  const [audioElement, setAudioElement] = useState<HTMLAudioElement | null>(null);
  const [playerSpeaking, setPlayerSpeaking] = useState(false);
  const selectedAvatar = avatarPresets.find((preset) => preset.id === avatarPresetId) ?? avatarPresets[0];
  const handlePresentationChange = useCallback(
    (presentation: { slides: unknown[] }) => setSlideTotal(presentation.slides.length),
    [setSlideTotal]
  );
  const handleSlideChange = useCallback((index: number) => setCurrentSlide(index + 1), [setCurrentSlide]);
  const avatarMotion: AvatarMotionState = playerSpeaking
    ? "speaking"
    : mapAppStatusToAvatarState({
    currentStatus,
    isPlaying,
    mode,
    takeoverActive
  });

  return (
    <section className="relative min-h-0 overflow-hidden bg-[#0D1B2A]">
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_20%_10%,rgba(0,212,170,0.16),transparent_30%),linear-gradient(135deg,rgba(30,58,95,0.46),rgba(13,27,42,0.9)_48%,rgba(5,12,20,1))]" />
      <div className="absolute inset-x-8 top-0 h-px bg-gradient-to-r from-transparent via-[#00D4AA]/45 to-transparent" />

      <div className="relative grid h-full min-h-0 p-4 md:p-6">
        <PPTPlayer
          onAudioElement={setAudioElement}
          onPresentationChange={handlePresentationChange}
          onSpeakingChange={setPlayerSpeaking}
          onSlideChange={handleSlideChange}
        />
      </div>

      {mode === "qa" && (
        <ChatPanel
          className="absolute bottom-6 left-6 top-6 z-20 max-h-[calc(100%-3rem)]"
          onClose={() => setMode("presentation")}
        />
      )}

      <AvatarView audioElement={audioElement} modelUrl={selectedAvatar?.modelUrl} motion={avatarMotion} />
    </section>
  );
}
