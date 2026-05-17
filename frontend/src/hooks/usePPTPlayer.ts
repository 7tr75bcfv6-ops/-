import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { PointerEvent } from "react";

import type { AnnotationStroke, AnnotationTool, LaserPoint } from "../components/PPTPlayer/PPTAnnotation";
import { resolveAssetUrl, synthesizeSpeech, uploadPresentation } from "../services/api";
import {
  createDemoPresentation,
  mapUploadedPresentation,
  type PPTPresentation
} from "../services/pptParser";
import { useAppStore } from "../stores/useAppStore";

interface UsePPTPlayerOptions {
  initialPresentation?: PPTPresentation;
  autoPlay?: boolean;
  externalAudioElement?: HTMLAudioElement | null;
  onAudioElement?: (element: HTMLAudioElement | null) => void;
  onSpeakingChange?: (speaking: boolean) => void;
  onSlideChange?: (index: number) => void;
  onVoiceCommand?: (command: string) => void;
}

interface PointerInfo {
  x: number;
  y: number;
  startX: number;
  startY: number;
}

export function usePPTPlayer(options: UsePPTPlayerOptions = {}) {
  const {
    autoPlay,
    externalAudioElement,
    initialPresentation,
    onAudioElement,
    onSlideChange,
    onSpeakingChange,
    onVoiceCommand
  } = options;
  const containerRef = useRef<HTMLDivElement | null>(null);
  const pointersRef = useRef(new Map<number, PointerInfo>());
  const longPressRef = useRef<number | null>(null);
  const pinchStartRef = useRef<{ distance: number; zoom: number } | null>(null);
  const recognitionRef = useRef<SpeechRecognition | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(externalAudioElement ?? null);
  const playingTokenRef = useRef(0);
  const autoAdvanceRef = useRef<number | null>(null);
  const speechEndTimerRef = useRef<number | null>(null);
  const isPlayingRef = useRef(Boolean(autoPlay));

  const [presentation, setPresentation] = useState<PPTPresentation>(
    initialPresentation ?? createDemoPresentation()
  );
  const [currentIndex, setCurrentIndex] = useState(0);
  const [isPlaying, setIsPlaying] = useState(Boolean(autoPlay));
  const [zoom, setZoom] = useState(1);
  const [annotationTool, setAnnotationTool] = useState<AnnotationTool>("none");
  const [annotations, setAnnotations] = useState<AnnotationStroke[]>([]);
  const [laserPoint, setLaserPoint] = useState<LaserPoint>({ x: 0, y: 0, visible: false });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [voiceListening, setVoiceListening] = useState(false);
  const [speechMode, setSpeechMode] = useState<"idle" | "backend" | "browser" | "muted">("idle");

  const { isMuted, setPlaying, speechRate, takeoverActive, volume } = useAppStore();

  const currentSlide = presentation.slides[currentIndex] ?? presentation.slides[0];

  useEffect(() => {
    isPlayingRef.current = isPlaying;
  }, [isPlaying]);

  useEffect(() => {
    if (externalAudioElement) {
      audioRef.current = externalAudioElement;
    }
  }, [externalAudioElement]);

  const setAudioElement = useCallback(
    (element: HTMLAudioElement | null) => {
      audioRef.current = element;
      onAudioElement?.(element);
    },
    [onAudioElement]
  );

  const setSpeaking = useCallback(
    (speaking: boolean) => {
      onSpeakingChange?.(speaking);
    },
    [onSpeakingChange]
  );

  const clearLongPress = useCallback(() => {
    if (longPressRef.current) {
      window.clearTimeout(longPressRef.current);
      longPressRef.current = null;
    }
  }, []);

  const goToSlide = useCallback(
    (index: number) => {
      const safeIndex = clamp(index, 0, Math.max(0, presentation.slides.length - 1));
      setCurrentIndex(safeIndex);
      onSlideChange?.(safeIndex);
    },
    [onSlideChange, presentation.slides.length]
  );

  const nextSlide = useCallback(() => {
    setCurrentIndex((index) => {
      const next = Math.min(index + 1, Math.max(0, presentation.slides.length - 1));
      onSlideChange?.(next);
      if (next === index) {
        setIsPlaying(false);
        setPlaying(false);
      }
      return next;
    });
  }, [onSlideChange, presentation.slides.length, setPlaying]);

  const previousSlide = useCallback(() => {
    setCurrentIndex((index) => {
      const next = Math.max(0, index - 1);
      onSlideChange?.(next);
      return next;
    });
  }, [onSlideChange]);

  const clearAutoAdvance = useCallback(() => {
    if (autoAdvanceRef.current) {
      window.clearTimeout(autoAdvanceRef.current);
      autoAdvanceRef.current = null;
    }
  }, []);

  const stopBrowserSpeech = useCallback(() => {
    window.speechSynthesis?.cancel();
    if (speechEndTimerRef.current) {
      window.clearTimeout(speechEndTimerRef.current);
      speechEndTimerRef.current = null;
    }
  }, []);

  const stopAudio = useCallback(() => {
    playingTokenRef.current += 1;
    clearAutoAdvance();
    stopBrowserSpeech();
    const audio = audioRef.current;
    if (audio) {
      audio.pause();
      audio.removeAttribute("src");
      audio.load();
    }
    setSpeaking(false);
    setSpeechMode("idle");
  }, [clearAutoAdvance, setSpeaking, stopBrowserSpeech]);

  const loadFile = useCallback(async (file: File) => {
    setLoading(true);
    setError(null);
    stopAudio();
    try {
      const uploaded = await uploadPresentation(file);
      const nextPresentation = mapUploadedPresentation(uploaded);
      setPresentation(nextPresentation);
      setCurrentIndex(0);
      setAnnotations([]);
      setZoom(1);
      setIsPlaying(false);
      setPlaying(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "PPT上传或转换失败");
    } finally {
      setLoading(false);
    }
  }, [setPlaying, stopAudio]);

  const togglePlay = useCallback(() => {
    setIsPlaying((value) => {
      const next = !value;
      setPlaying(next);
      if (!next) stopAudio();
      return next;
    });
  }, [setPlaying, stopAudio]);

  const setPlayback = useCallback(
    (playing: boolean) => {
      setIsPlaying(playing);
      setPlaying(playing);
      if (!playing) stopAudio();
    },
    [setPlaying, stopAudio]
  );
  const zoomIn = useCallback(() => setZoom((value) => clamp(Number((value + 0.1).toFixed(2)), 0.5, 2.5)), []);
  const zoomOut = useCallback(() => setZoom((value) => clamp(Number((value - 0.1).toFixed(2)), 0.5, 2.5)), []);
  const resetZoom = useCallback(() => setZoom(1), []);

  const addAnnotation = useCallback((stroke: AnnotationStroke) => {
    setAnnotations((items) => [...items, stroke]);
  }, []);

  const clearAnnotations = useCallback((slideOnly = false) => {
    if (slideOnly && currentSlide) {
      setAnnotations((items) => items.filter((stroke) => stroke.slideId !== currentSlide.id));
      return;
    }
    setAnnotations([]);
  }, [currentSlide]);

  const toggleFullscreen = useCallback(async () => {
    const element = containerRef.current;
    if (!element) return;
    if (!document.fullscreenElement) {
      await element.requestFullscreen?.();
    } else {
      await document.exitFullscreen?.();
    }
  }, []);

  const handleVoiceCommand = useCallback(
    (rawCommand: string) => {
      const command = rawCommand.trim();
      if (!command) return false;
      onVoiceCommand?.(command);

      if (/下一页|下页|下一张|next/i.test(command)) {
        nextSlide();
        return true;
      }
      if (/上一页|上页|上一张|previous|prev/i.test(command)) {
        previousSlide();
        return true;
      }
      const pageMatch = command.match(/(?:跳到|打开|切到|第)\s*(\d+)\s*页?/);
      if (pageMatch) {
        goToSlide(Number(pageMatch[1]) - 1);
        return true;
      }
      if (/开始|播放|继续/.test(command)) {
        setPlayback(true);
        return true;
      }
      if (/暂停|停止/.test(command)) {
        setPlayback(false);
        return true;
      }
      if (/放大/.test(command)) {
        zoomIn();
        return true;
      }
      if (/缩小/.test(command)) {
        zoomOut();
        return true;
      }
      return false;
    },
    [goToSlide, nextSlide, onVoiceCommand, previousSlide, setPlayback, zoomIn, zoomOut]
  );

  const startVoiceControl = useCallback(() => {
    const SpeechRecognitionCtor = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognitionCtor) {
      setError("当前浏览器不支持语音识别。");
      return;
    }
    const recognition = new SpeechRecognitionCtor();
    recognition.lang = "zh-CN";
    recognition.continuous = true;
    recognition.interimResults = false;
    recognition.onresult = (event) => {
      const result = event.results[event.results.length - 1];
      const text = result?.[0]?.transcript ?? "";
      handleVoiceCommand(text);
    };
    recognition.onend = () => setVoiceListening(false);
    recognition.onerror = () => setVoiceListening(false);
    recognitionRef.current = recognition;
    recognition.start();
    setVoiceListening(true);
  }, [handleVoiceCommand]);

  const stopVoiceControl = useCallback(() => {
    recognitionRef.current?.stop();
    recognitionRef.current = null;
    setVoiceListening(false);
  }, []);

  const speakWithBrowser = useCallback(
    (text: string, token: number) => {
      if (
        !("speechSynthesis" in window) ||
        typeof window.SpeechSynthesisUtterance === "undefined" ||
        !text.trim() ||
        isMuted ||
        volume <= 0
      ) {
        setSpeechMode(isMuted || volume <= 0 ? "muted" : "idle");
        return false;
      }
      stopBrowserSpeech();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = "zh-CN";
      utterance.rate = speechRate;
      utterance.volume = Math.max(0, Math.min(1, volume / 100));
      utterance.onstart = () => {
        if (playingTokenRef.current !== token) return;
        setSpeechMode("browser");
        setSpeaking(true);
      };
      utterance.onend = () => {
        if (playingTokenRef.current !== token) return;
        setSpeaking(false);
      };
      utterance.onerror = () => {
        if (playingTokenRef.current !== token) return;
        setSpeaking(false);
      };
      window.speechSynthesis.speak(utterance);
      speechEndTimerRef.current = window.setTimeout(() => {
        if (playingTokenRef.current === token) setSpeaking(false);
      }, Math.max(1200, text.length * 180));
      return true;
    },
    [isMuted, setSpeaking, speechRate, stopBrowserSpeech, volume]
  );

  const playCurrentSpeech = useCallback(async () => {
    if (!currentSlide || !isPlayingRef.current) return;
    const token = playingTokenRef.current + 1;
    playingTokenRef.current = token;
    clearAutoAdvance();
    stopBrowserSpeech();
    const currentAudio = audioRef.current;
    if (currentAudio) {
      currentAudio.pause();
      currentAudio.removeAttribute("src");
      currentAudio.load();
    }
    setSpeaking(false);

    const script = currentSlide.notes || `现在为您介绍第${currentSlide.index}页。`;
    let advancedByAudio = false;

    if (!isMuted && volume > 0) {
      try {
        const result = await synthesizeSpeech(script, { rate: speechRate, volume });
        if (playingTokenRef.current !== token || !isPlayingRef.current) return;
        const audioUrl = resolveAssetUrl(result.audio_url);
        if (audioUrl) {
          const audio = audioRef.current ?? new Audio();
          audio.preload = "auto";
          audio.volume = Math.max(0, Math.min(1, volume / 100));
          audio.playbackRate = speechRate;
          audio.src = audioUrl;
          setAudioElement(audio);
          setSpeechMode("backend");
          setSpeaking(true);
          audio.onended = () => {
            if (playingTokenRef.current !== token) return;
            setSpeaking(false);
            if (isPlayingRef.current) nextSlide();
          };
          audio.onerror = () => {
            if (playingTokenRef.current !== token) return;
            setSpeaking(false);
            if (!speakWithBrowser(script, token)) scheduleAdvance(token, currentSlide.duration);
          };
          await audio.play();
          advancedByAudio = true;
        } else {
          speakWithBrowser(result.subtitle || script, token);
        }
      } catch {
        if (playingTokenRef.current === token) {
          speakWithBrowser(script, token);
        }
      }
    } else {
      setSpeechMode("muted");
    }

    if (!advancedByAudio && playingTokenRef.current === token) {
      scheduleAdvance(token, currentSlide.duration);
    }
  }, [
    clearAutoAdvance,
    currentSlide,
    isMuted,
    nextSlide,
    setAudioElement,
    setSpeaking,
    speechRate,
    speakWithBrowser,
    stopBrowserSpeech,
    volume
  ]);

  function scheduleAdvance(token: number, duration: number) {
    clearAutoAdvance();
    autoAdvanceRef.current = window.setTimeout(() => {
      if (playingTokenRef.current === token && isPlayingRef.current) nextSlide();
    }, Math.max(5, duration) * 1000);
  }

  useEffect(() => {
    if (!isPlaying || !currentSlide) {
      return;
    }
    void playCurrentSpeech();
    return () => {
      clearAutoAdvance();
    };
  }, [clearAutoAdvance, currentIndex, currentSlide, isPlaying, playCurrentSpeech, stopAudio]);

  useEffect(() => {
    const audio = audioRef.current;
    if (audio) {
      audio.volume = isMuted ? 0 : Math.max(0, Math.min(1, volume / 100));
      audio.playbackRate = speechRate;
    }
    if (isMuted && isPlaying) {
      stopBrowserSpeech();
      setSpeaking(false);
      setSpeechMode("muted");
    }
  }, [isMuted, isPlaying, setSpeaking, speechRate, stopBrowserSpeech, volume]);

  useEffect(() => {
    if (takeoverActive && isPlaying) {
      setPlayback(false);
    }
  }, [isPlaying, setPlayback, takeoverActive]);

  useEffect(() => {
    return () => stopAudio();
  }, [stopAudio]);

  const handlePointerDown = useCallback(
    (event: PointerEvent<HTMLDivElement>) => {
      pointersRef.current.set(event.pointerId, {
        x: event.clientX,
        y: event.clientY,
        startX: event.clientX,
        startY: event.clientY
      });

      if (pointersRef.current.size === 1) {
        longPressRef.current = window.setTimeout(() => {
          setAnnotationTool((tool) => (tool === "none" ? "laser" : tool));
        }, 560);
      }

      if (pointersRef.current.size === 2) {
        clearLongPress();
        const points = Array.from(pointersRef.current.values());
        pinchStartRef.current = {
          distance: distance(points[0], points[1]),
          zoom
        };
      }
    },
    [clearLongPress, zoom]
  );

  const handlePointerMove = useCallback((event: PointerEvent<HTMLDivElement>) => {
    const pointer = pointersRef.current.get(event.pointerId);
    if (!pointer) return;
    pointer.x = event.clientX;
    pointer.y = event.clientY;

    if (pointersRef.current.size === 2 && pinchStartRef.current) {
      const points = Array.from(pointersRef.current.values());
      const nextDistance = distance(points[0], points[1]);
      const ratio = nextDistance / Math.max(1, pinchStartRef.current.distance);
      setZoom(clamp(Number((pinchStartRef.current.zoom * ratio).toFixed(2)), 0.5, 2.5));
    }

    if (Math.abs(pointer.x - pointer.startX) > 12 || Math.abs(pointer.y - pointer.startY) > 12) {
      clearLongPress();
    }
  }, []);

  const handlePointerUp = useCallback(
    (event: PointerEvent<HTMLDivElement>) => {
      const pointer = pointersRef.current.get(event.pointerId);
      pointersRef.current.delete(event.pointerId);
      clearLongPress();
      if (pointersRef.current.size < 2) {
        pinchStartRef.current = null;
      }
      if (!pointer || annotationTool !== "none") return;

      const deltaX = pointer.x - pointer.startX;
      const deltaY = pointer.y - pointer.startY;
      if (Math.abs(deltaX) > 70 && Math.abs(deltaY) < 90) {
        if (deltaX < 0) nextSlide();
        else previousSlide();
      }
    },
    [annotationTool, nextSlide, previousSlide]
  );

  const progress = useMemo(() => {
    if (presentation.slides.length <= 1) return 1;
    return currentIndex / (presentation.slides.length - 1);
  }, [currentIndex, presentation.slides.length]);

  return {
    annotationEnabled: annotationTool !== "none",
    annotationTool,
    annotations,
    clearAnnotations,
    containerRef,
    currentIndex,
    currentSlide,
    error,
    goToSlide,
    handlePointerDown,
    handlePointerMove,
    handlePointerUp,
    handleVoiceCommand,
    isPlaying,
    laserPoint,
    loadFile,
    loading,
    nextSlide,
    presentation,
    previousSlide,
    progress,
    resetZoom,
    setAnnotationTool,
    setIsPlaying: setPlayback,
    setLaserPoint,
    setPresentation,
    setAudioElement,
    startVoiceControl,
    stopVoiceControl,
    speechMode,
    toggleFullscreen,
    togglePlay,
    voiceListening,
    zoom,
    zoomIn,
    zoomOut,
    addAnnotation
  };
}

function distance(a: PointerInfo, b: PointerInfo) {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value));
}
