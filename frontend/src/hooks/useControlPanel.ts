import { useCallback, useEffect, useMemo, useState } from "react";

import { type AppMode, type AvatarPresetId, useAppStore } from "../stores/useAppStore";

export const CONTROL_PANEL_EVENT = "zhishoutong:control-panel";

export type ControlPanelCommand =
  | { type: "previous" }
  | { type: "next" }
  | { type: "togglePlay" }
  | { type: "setPlaying"; playing: boolean }
  | { type: "goToSlide"; slideIndex: number }
  | { type: "setMode"; mode: AppMode };

function emitControlCommand(command: ControlPanelCommand) {
  window.dispatchEvent(new CustomEvent<ControlPanelCommand>(CONTROL_PANEL_EVENT, { detail: command }));
}

function shouldIgnoreShortcut(event: KeyboardEvent) {
  const target = event.target as HTMLElement | null;
  const tagName = target?.tagName;
  return target?.isContentEditable || tagName === "INPUT" || tagName === "TEXTAREA" || tagName === "SELECT";
}

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value));
}

export function useControlPanel() {
  const {
    currentSlide,
    avatarPresetId,
    avatarPresets,
    isMuted,
    isPlaying,
    mode,
    nextSlide,
    previousSlide,
    releaseTakeover,
    setCurrentSlide,
    setAvatarPreset,
    setMode,
    setPlaying,
    setSpeechRate,
    setVolume,
    slideTotal,
    speechRate,
    takeoverActive,
    toggleMode,
    toggleMute,
    togglePlay,
    triggerTakeover,
    volume
  } = useAppStore();

  const [settingsOpen, setSettingsOpen] = useState(false);
  const [takeoverConfirmOpen, setTakeoverConfirmOpen] = useState(false);

  const totalSlides = Math.max(1, slideTotal);
  const progress = useMemo(() => {
    if (totalSlides <= 1) return 100;
    return ((currentSlide - 1) / (totalSlides - 1)) * 100;
  }, [currentSlide, totalSlides]);

  const goPrevious = useCallback(() => {
    previousSlide();
    emitControlCommand({ type: "previous" });
  }, [previousSlide]);

  const goNext = useCallback(() => {
    nextSlide();
    emitControlCommand({ type: "next" });
  }, [nextSlide]);

  const togglePlayback = useCallback(() => {
    togglePlay();
    emitControlCommand({ type: "togglePlay" });
  }, [togglePlay]);

  const setPlayback = useCallback(
    (playing: boolean) => {
      setPlaying(playing);
      emitControlCommand({ type: "setPlaying", playing });
    },
    [setPlaying]
  );

  const seekToProgress = useCallback(
    (value: number) => {
      const safeProgress = clamp(value, 0, 100);
      const nextSlideNumber =
        totalSlides <= 1 ? 1 : Math.round((safeProgress / 100) * (totalSlides - 1)) + 1;
      setCurrentSlide(nextSlideNumber);
      emitControlCommand({ type: "goToSlide", slideIndex: nextSlideNumber - 1 });
    },
    [setCurrentSlide, totalSlides]
  );

  const changeVolume = useCallback(
    (value: number) => {
      setVolume(clamp(Math.round(value), 0, 100));
    },
    [setVolume]
  );

  const changeSpeechRate = useCallback(
    (value: number) => {
      setSpeechRate(clamp(Number(value.toFixed(1)), 0.6, 1.6));
    },
    [setSpeechRate]
  );

  const changeMode = useCallback(
    (nextMode: AppMode) => {
      setMode(nextMode);
      emitControlCommand({ type: "setMode", mode: nextMode });
    },
    [setMode]
  );

  const changeAvatarPreset = useCallback(
    (presetId: AvatarPresetId) => {
      setAvatarPreset(presetId);
    },
    [setAvatarPreset]
  );

  const requestTakeover = useCallback(() => {
    if (takeoverActive) {
      releaseTakeover();
      emitControlCommand({ type: "setPlaying", playing: false });
      return;
    }
    setTakeoverConfirmOpen(true);
  }, [releaseTakeover, takeoverActive]);

  const confirmTakeover = useCallback(() => {
    triggerTakeover();
    emitControlCommand({ type: "setPlaying", playing: false });
    setTakeoverConfirmOpen(false);
  }, [triggerTakeover]);

  const cancelTakeover = useCallback(() => setTakeoverConfirmOpen(false), []);

  const resetSettings = useCallback(() => {
    changeVolume(72);
    changeSpeechRate(1);
    changeMode("presentation");
    changeAvatarPreset("business");
  }, [changeAvatarPreset, changeMode, changeSpeechRate, changeVolume]);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (shouldIgnoreShortcut(event)) return;

      if (event.key === " ") {
        event.preventDefault();
        togglePlayback();
        return;
      }
      if (event.key === "ArrowLeft") {
        event.preventDefault();
        goPrevious();
        return;
      }
      if (event.key === "ArrowRight") {
        event.preventDefault();
        goNext();
        return;
      }
      if (event.key.toLowerCase() === "m") {
        event.preventDefault();
        toggleMode();
        return;
      }
      if (event.key.toLowerCase() === "p") {
        event.preventDefault();
        changeMode("presentation");
        return;
      }
      if (event.key.toLowerCase() === "q") {
        event.preventDefault();
        changeMode("qa");
        return;
      }
      if (event.key === "Escape") {
        setSettingsOpen(false);
        setTakeoverConfirmOpen(false);
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [changeMode, goNext, goPrevious, toggleMode, togglePlayback]);

  return {
    avatarPresetId,
    avatarPresets,
    cancelTakeover,
    changeAvatarPreset,
    changeMode,
    changeSpeechRate,
    changeVolume,
    confirmTakeover,
    currentSlide,
    goNext,
    goPrevious,
    isMuted,
    isPlaying,
    mode,
    progress,
    requestTakeover,
    resetSettings,
    seekToProgress,
    setPlayback,
    setSettingsOpen,
    settingsOpen,
    speechRate,
    takeoverActive,
    takeoverConfirmOpen,
    toggleMute,
    togglePlayback,
    totalSlides,
    volume
  };
}
