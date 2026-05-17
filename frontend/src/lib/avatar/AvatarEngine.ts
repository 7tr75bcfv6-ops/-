import { Application } from "pixi.js";
import type { ICanvas } from "pixi.js";

import {
  AvatarExpression,
  ExpressionController,
  type EmotionParams
} from "./ExpressionController";
import { EyeTracker } from "./EyeTracker";
import { LipSyncController } from "./LipSyncController";
import {
  type FitModelOptions,
  type Live2DModelInstance,
  ModelLoader
} from "./ModelLoader";
import {
  AvatarMotion,
  MotionController,
  MotionPriority
} from "./MotionController";

export { AvatarExpression } from "./ExpressionController";
export type { EmotionParams } from "./ExpressionController";
export { AvatarMotion, MotionPriority } from "./MotionController";
export type { Live2DModelInstance } from "./ModelLoader";

export type AvatarEngineStatus = "idle" | "loading" | "ready" | "error" | "destroyed";

export interface AvatarEngineOptions {
  modelUrl: string;
  width?: number;
  height?: number;
  backgroundAlpha?: number;
  autoStart?: boolean;
  resolution?: number;
  fitRatio?: number;
}

export interface AvatarEngineSnapshot {
  status: AvatarEngineStatus;
  motion: AvatarMotion;
  expression: AvatarExpression;
  mouthOpen: number;
  volume: number;
  gazeX: number;
  gazeY: number;
  error?: string;
}

type AvatarEngineListener = (snapshot: AvatarEngineSnapshot) => void;

export class AvatarEngine {
  readonly modelLoader = new ModelLoader();
  readonly motionController = new MotionController();
  readonly expressionController = new ExpressionController();
  readonly lipSyncController = new LipSyncController();
  readonly eyeTracker = new EyeTracker();

  private app?: Application;
  private model?: Live2DModelInstance;
  private host?: HTMLElement;
  private width: number;
  private height: number;
  private modelUrl: string;
  private fitRatio: number;
  private status: AvatarEngineStatus = "idle";
  private error?: string;
  private listeners = new Set<AvatarEngineListener>();
  private destroyed = false;

  constructor(options: AvatarEngineOptions) {
    this.modelUrl = options.modelUrl;
    this.width = options.width ?? 200;
    this.height = options.height ?? 200;
    this.fitRatio = options.fitRatio ?? 0.92;

    if (options.autoStart !== false && typeof document !== "undefined") {
      // Mounting still needs an explicit host element, so autoStart is reserved
      // for callers that create the engine before the DOM ref is available.
    }
  }

  async mount(host: HTMLElement) {
    this.host = host;
    this.destroyed = false;
    this.setStatus("loading");

    try {
      this.app = new Application({
        width: this.width,
        height: this.height,
        backgroundAlpha: 0,
        antialias: true,
        autoDensity: true,
        resolution: Math.min(window.devicePixelRatio || 1, 2)
      });

      host.innerHTML = "";
      const canvas = this.app.view as ICanvas as HTMLCanvasElement;
      canvas.style.width = "100%";
      canvas.style.height = "100%";
      canvas.style.display = "block";
      host.appendChild(canvas);

      this.model = await this.modelLoader.load(this.modelUrl, {
        autoInteract: false,
        idleMotionGroup: "Idle",
        motionPreload: "IDLE"
      });

      if (this.destroyed || !this.app) {
        this.model.destroy({ children: true });
        return;
      }

      this.attachControllers(this.model);
      this.fitModel();
      this.app.stage.addChild(this.model);
      this.app.ticker.add(this.update);
      this.setStatus("ready");
      await this.expressionController.setExpression(AvatarExpression.NEUTRAL, 1);
      await this.motionController.play(AvatarMotion.IDLE, MotionPriority.IDLE);
      this.emit();
    } catch (error) {
      this.error = error instanceof Error ? error.message : String(error);
      this.setStatus("error");
      this.disposePixi();
    }
  }

  async loadModel(modelUrl: string) {
    this.modelUrl = modelUrl;
    if (!this.host) return;
    this.disposePixi();
    await this.mount(this.host);
  }

  resize(width: number, height: number) {
    this.width = width;
    this.height = height;
    this.app?.renderer.resize(width, height);
    this.fitModel();
    this.emit();
  }

  async playMotion(motion: AvatarMotion, priority = MotionPriority.NORMAL) {
    const ok = await this.motionController.play(motion, priority);
    this.emit();
    return ok;
  }

  async setExpression(expression: AvatarExpression, intensity = 1) {
    const ok = await this.expressionController.setExpression(expression, intensity);
    this.emit();
    return ok;
  }

  async setEmotion(params: EmotionParams) {
    const ok = await this.expressionController.setEmotion(params);
    this.emit();
    return ok;
  }

  attachAudioElement(element: HTMLMediaElement, outputGain = 1) {
    this.lipSyncController.attachMediaElement(element, outputGain);
  }

  attachAudioStream(stream: MediaStream) {
    this.lipSyncController.attachMediaStream(stream);
  }

  attachAudioAnalyzer(analyzer: AnalyserNode) {
    this.lipSyncController.attachAnalyzer(analyzer);
  }

  lookAt(clientX: number, clientY: number, bounds?: DOMRect, instant = false) {
    const rect = bounds ?? this.host?.getBoundingClientRect();
    if (!rect) return;
    this.eyeTracker.lookAtClientPoint(clientX, clientY, rect, instant);
  }

  lookAtNormalized(x: number, y: number, instant = false) {
    this.eyeTracker.lookAtNormalized(x, y, instant);
  }

  setMouthOpen(value: number) {
    this.lipSyncController.setMouthOpen(value);
    this.emit();
  }

  getSnapshot(): AvatarEngineSnapshot {
    const lip = this.lipSyncController.getSnapshot();
    const gaze = this.eyeTracker.getSnapshot();
    return {
      status: this.status,
      motion: this.motionController.motion,
      expression: this.expressionController.expression,
      mouthOpen: lip.mouthOpen,
      volume: lip.volume,
      gazeX: gaze.currentX,
      gazeY: gaze.currentY,
      error: this.error
    };
  }

  subscribe(listener: AvatarEngineListener) {
    this.listeners.add(listener);
    listener(this.getSnapshot());
    return () => {
      this.listeners.delete(listener);
    };
  }

  destroy() {
    this.destroyed = true;
    this.setStatus("destroyed");
    this.motionController.dispose();
    this.expressionController.dispose();
    this.lipSyncController.dispose();
    this.eyeTracker.dispose();
    this.disposePixi();
    this.listeners.clear();
  }

  private update = () => {
    const deltaSeconds = (this.app?.ticker.deltaMS ?? 16.67) / 1000;
    this.motionController.update(deltaSeconds);
    this.eyeTracker.update(deltaSeconds);
    this.lipSyncController.update(deltaSeconds);
    this.expressionController.applyProceduralExpression();
    this.emit();
  };

  private attachControllers(model: Live2DModelInstance) {
    this.motionController.attach(model);
    this.expressionController.attach(model);
    this.lipSyncController.attach(model);
    this.eyeTracker.attach(model);
  }

  private fitModel(options: Partial<FitModelOptions> = {}) {
    if (!this.model) return;
    this.modelLoader.fitModel(this.model, {
      width: this.width,
      height: this.height,
      fitRatio: this.fitRatio,
      ...options
    });
  }

  private disposePixi() {
    if (this.app) {
      this.app.ticker.remove(this.update);
    }
    this.modelLoader.destroy();
    this.model = undefined;
    this.app?.destroy(true, { children: true, texture: true, baseTexture: true });
    this.app = undefined;
    if (this.host) {
      this.host.innerHTML = "";
    }
  }

  private setStatus(status: AvatarEngineStatus) {
    this.status = status;
    this.emit();
  }

  private emit() {
    const snapshot = this.getSnapshot();
    this.listeners.forEach((listener) => listener(snapshot));
  }
}
