import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { AvatarController, type AvatarControllerOptions } from "../components/Avatar/AvatarController";
import type { AvatarMotionState, AvatarStateSnapshot } from "../components/Avatar/AvatarState";
import { createAvatarStateSnapshot } from "../components/Avatar/AvatarState";

export interface UseAvatarOptions extends AvatarControllerOptions {
  motion?: AvatarMotionState;
  audioElement?: HTMLMediaElement | null;
  audioAnalyzer?: AnalyserNode | null;
  enabled?: boolean;
}

export function useAvatar(options: UseAvatarOptions = {}) {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const controllerRef = useRef<AvatarController | null>(null);
  const [snapshot, setSnapshot] = useState<AvatarStateSnapshot>(() => createAvatarStateSnapshot());

  const controllerOptions = useMemo<AvatarControllerOptions>(
    () => ({
      modelUrl: options.modelUrl,
      width: options.width,
      height: options.height,
      mouthOpenId: options.mouthOpenId,
      sensitivity: options.sensitivity
    }),
    [options.height, options.modelUrl, options.mouthOpenId, options.sensitivity, options.width]
  );

  useEffect(() => {
    if (options.enabled === false || !hostRef.current) return;

    const controller = new AvatarController(controllerOptions);
    controllerRef.current = controller;
    const unsubscribe = controller.stateStore.subscribe(setSnapshot);
    void controller.mount(hostRef.current);

    return () => {
      unsubscribe();
      controller.destroy();
      if (controllerRef.current === controller) {
        controllerRef.current = null;
      }
    };
  }, [controllerOptions, options.enabled]);

  useEffect(() => {
    if (options.motion) {
      controllerRef.current?.setMotion(options.motion);
    }
  }, [options.motion]);

  useEffect(() => {
    if (options.audioElement) {
      controllerRef.current?.attachAudioElement(options.audioElement);
    }
  }, [options.audioElement]);

  useEffect(() => {
    if (options.audioAnalyzer) {
      controllerRef.current?.setExternalAnalyzer(options.audioAnalyzer);
    }
  }, [options.audioAnalyzer]);

  const setMotion = useCallback((motion: AvatarMotionState) => {
    controllerRef.current?.setMotion(motion);
  }, []);

  const lookAt = useCallback((clientX: number, clientY: number, bounds?: DOMRect) => {
    controllerRef.current?.lookAt(clientX, clientY, bounds);
  }, []);

  const attachAudioElement = useCallback((element: HTMLMediaElement) => {
    controllerRef.current?.attachAudioElement(element);
  }, []);

  const attachAudioStream = useCallback((stream: MediaStream) => {
    controllerRef.current?.attachAudioStream(stream);
  }, []);

  return {
    hostRef,
    controller: controllerRef.current,
    snapshot,
    setMotion,
    lookAt,
    attachAudioElement,
    attachAudioStream
  };
}
