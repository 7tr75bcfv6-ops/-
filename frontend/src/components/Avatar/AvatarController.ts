import { Application, Container } from "pixi.js";
import type { ICanvas } from "pixi.js";

import {
  type AvatarMotionState,
  AvatarStateStore,
  type AvatarStateSnapshot
} from "./AvatarState";
import { DEFAULT_MOUTH_OPEN_ID, LipSync } from "./LipSync";

type Live2DModelLike = Container & {
  anchor?: { set: (x: number, y?: number) => void };
  focus?: (x: number, y: number, instant?: boolean) => void;
  motion?: (group: string, index?: number, priority?: number) => Promise<boolean>;
  expression?: (id?: number | string) => Promise<boolean>;
  stopMotions?: () => void;
  internalModel?: {
    coreModel?: Record<string, unknown>;
  };
};

interface Live2DModule {
  Live2DModel: {
    from: (source: string, options?: Record<string, unknown>) => Promise<Live2DModelLike>;
  };
}

export interface AvatarControllerOptions {
  modelUrl?: string;
  width?: number;
  height?: number;
  mouthOpenId?: string;
  sensitivity?: number;
  autoStart?: boolean;
}

const MOTION_GROUPS: Record<AvatarMotionState, string[]> = {
  idle: ["Idle", "idle"],
  speaking: ["Speaking", "Talk", "TapBody", "tap_body", "Motion"],
  listening: ["Listening", "Nod", "Idle", "idle"],
  thinking: ["Thinking", "Think", "TapHead", "tap_head"]
};

const EXPRESSION_NAMES: Partial<Record<AvatarMotionState, string[]>> = {
  idle: ["default", "normal"],
  speaking: ["smile", "happy"],
  listening: ["serious", "normal"],
  thinking: ["thinking", "serious"]
};

const PARAM_ALIASES = {
  mouth: [DEFAULT_MOUTH_OPEN_ID, "PARAM_MOUTH_OPEN_Y", "ParamMouthOpenY"],
  angleX: ["ParamAngleX", "PARAM_ANGLE_X"],
  angleY: ["ParamAngleY", "PARAM_ANGLE_Y"],
  angleZ: ["ParamAngleZ", "PARAM_ANGLE_Z"],
  eyeX: ["ParamEyeBallX", "PARAM_EYE_BALL_X"],
  eyeY: ["ParamEyeBallY", "PARAM_EYE_BALL_Y"],
  bodyX: ["ParamBodyAngleX", "PARAM_BODY_ANGLE_X"],
  breath: ["ParamBreath", "PARAM_BREATH"],
  armLeft: ["ParamArmLA", "ParamArmLeft", "PARAM_ARM_L_A"],
  armRight: ["ParamArmRA", "ParamArmRight", "PARAM_ARM_R_A"]
};

export class AvatarController {
  readonly stateStore: AvatarStateStore;
  readonly lipSync: LipSync;
  private app?: Application;
  private model?: Live2DModelLike;
  private host?: HTMLElement;
  private frameSeconds = 0;
  private desiredMotion: AvatarMotionState = "idle";
  private lastMotion?: AvatarMotionState;
  private gaze = { x: 0, y: 0 };
  private mouthOpenId: string;
  private width: number;
  private height: number;
  private modelUrl: string;
  private destroyed = false;

  constructor(options: AvatarControllerOptions = {}) {
    this.width = options.width ?? 200;
    this.height = options.height ?? 200;
    this.modelUrl = options.modelUrl ?? "/avatar/model.json";
    this.mouthOpenId = options.mouthOpenId ?? DEFAULT_MOUTH_OPEN_ID;
    this.stateStore = new AvatarStateStore({ renderStatus: "idle" });
    this.lipSync = new LipSync({
      mouthOpenId: this.mouthOpenId,
      sensitivity: options.sensitivity
    });
  }

  get snapshot(): AvatarStateSnapshot {
    return this.stateStore.getSnapshot();
  }

  async mount(host: HTMLElement) {
    this.host = host;
    this.destroyed = false;
    this.stateStore.setRenderStatus("loading");

    try {
      const app = new Application({
        width: this.width,
        height: this.height,
        backgroundAlpha: 0,
        antialias: true,
        autoDensity: true,
        resolution: Math.min(window.devicePixelRatio || 1, 2)
      });
      this.app = app;
      host.innerHTML = "";
      const canvas = app.view as ICanvas as HTMLCanvasElement;
      host.appendChild(canvas);
      canvas.style.width = "100%";
      canvas.style.height = "100%";

      const live2dModule = (await import("pixi-live2d-display-lipsyncpatch/cubism4")) as Live2DModule;
      this.model = await live2dModule.Live2DModel.from(this.modelUrl, {
        autoInteract: false,
        idleMotionGroup: "Idle",
        motionPreload: "IDLE"
      });

      if (this.destroyed || !this.app) {
        this.model.destroy();
        return;
      }

      this.fitModel();
      this.app.stage.addChild(this.model);
      this.app.ticker.add(this.update);
      this.stateStore.setRenderStatus("ready");
      await this.playMotion(this.desiredMotion);
    } catch (error) {
      this.stateStore.setRenderStatus("fallback", error instanceof Error ? error.message : String(error));
      this.disposePixi();
    }
  }

  resize(width: number, height: number) {
    this.width = width;
    this.height = height;
    this.app?.renderer.resize(width, height);
    this.fitModel();
  }

  setMotion(motion: AvatarMotionState) {
    this.desiredMotion = motion;
    this.stateStore.setMotion(motion);
    if (this.lastMotion !== motion) {
      void this.playMotion(motion);
    }
  }

  lookAt(clientX: number, clientY: number, bounds?: DOMRect) {
    const box = bounds ?? this.host?.getBoundingClientRect();
    if (!box) return;
    const x = ((clientX - box.left) / box.width - 0.5) * 2;
    const y = ((clientY - box.top) / box.height - 0.5) * -2;
    this.setGaze(x, y);
  }

  setGaze(x: number, y: number, instant = false) {
    this.gaze.x = this.clamp(x, -1, 1);
    this.gaze.y = this.clamp(y, -1, 1);
    this.model?.focus?.(this.gaze.x, this.gaze.y, instant);
    this.stateStore.setState({ gazeX: this.gaze.x, gazeY: this.gaze.y });
  }

  attachAudioElement(element: HTMLMediaElement) {
    this.lipSync.attachMediaElement(element);
  }

  attachAudioStream(stream: MediaStream) {
    this.lipSync.attachMediaStream(stream);
  }

  setExternalAnalyzer(analyzer: AnalyserNode) {
    this.lipSync.attachAnalyzer(analyzer);
  }

  destroy() {
    this.destroyed = true;
    this.lipSync.dispose();
    this.disposePixi();
    this.stateStore.setRenderStatus("idle");
  }

  private update = () => {
    const deltaSeconds = (this.app?.ticker.deltaMS ?? 16.67) / 1000;
    this.frameSeconds += deltaSeconds;
    const state = this.desiredMotion;
    const breath = 0.5 + Math.sin(this.frameSeconds * 2.2) * 0.28;
    const idleSway = Math.sin(this.frameSeconds * 1.4);

    this.setParamAliases(PARAM_ALIASES.breath, breath);
    this.setParamAliases(PARAM_ALIASES.angleX, this.gaze.x * 18 + idleSway * 2);
    this.setParamAliases(PARAM_ALIASES.angleY, this.gaze.y * 12);
    this.setParamAliases(PARAM_ALIASES.eyeX, this.gaze.x * 0.8);
    this.setParamAliases(PARAM_ALIASES.eyeY, this.gaze.y * 0.65);
    this.setParamAliases(PARAM_ALIASES.bodyX, this.gaze.x * 6 + idleSway * 1.6);

    if (state === "speaking") {
      const mouth = this.lipSync.ready
        ? this.lipSync.update(deltaSeconds * 60)
        : 0.18 + Math.max(0, Math.sin(this.frameSeconds * 18)) * 0.52;
      this.setMouthOpen(mouth);
    } else {
      this.setMouthOpen(Math.max(0, this.snapshot.mouthOpen - 0.08));
    }

    if (state === "listening") {
      const nod = Math.sin(this.frameSeconds * 3.1) * 4;
      this.setParamAliases(PARAM_ALIASES.angleY, nod + this.gaze.y * 10);
      this.stateStore.setState({ nod });
    }

    if (state === "thinking") {
      this.setParamAliases(PARAM_ALIASES.angleY, -9);
      this.setParamAliases(PARAM_ALIASES.eyeY, 0.55);
      this.setParamAliases(PARAM_ALIASES.armLeft, 0.82);
      this.setParamAliases(PARAM_ALIASES.armRight, 0.26);
    } else {
      this.setParamAliases(PARAM_ALIASES.armLeft, 0);
      this.setParamAliases(PARAM_ALIASES.armRight, 0);
    }
  };

  private async playMotion(motion: AvatarMotionState) {
    if (!this.model) return;
    this.lastMotion = motion;
    this.model.stopMotions?.();

    const expressions = EXPRESSION_NAMES[motion] ?? [];
    for (const expression of expressions) {
      try {
        const ok = await this.model.expression?.(expression);
        if (ok) break;
      } catch {
        break;
      }
    }

    for (const group of MOTION_GROUPS[motion]) {
      try {
        const ok = await this.model.motion?.(group);
        if (ok) return;
      } catch {
        continue;
      }
    }
  }

  private fitModel() {
    if (!this.model) return;
    this.model.anchor?.set(0.5, 0.5);
    this.model.position.set(this.width / 2, this.height * 0.88);
    const baseWidth = Math.max(this.model.width || 1, this.model.height || 1);
    const scale = Math.min(this.width * 0.86, this.height * 1.28) / baseWidth;
    this.model.scale.set(scale);
  }

  private setMouthOpen(value: number) {
    const mouthOpen = this.clamp(value, 0, 1);
    this.setParamAliases([this.mouthOpenId, ...PARAM_ALIASES.mouth], mouthOpen);
    this.stateStore.setState({ mouthOpen });
  }

  private setParamAliases(ids: string[], value: number) {
    const used = new Set<string>();
    ids.forEach((id) => {
      if (!used.has(id)) {
        used.add(id);
        this.setParameter(id, value);
      }
    });
  }

  private setParameter(id: string, value: number) {
    const coreModel = this.model?.internalModel?.coreModel;
    if (!coreModel) return;

    const setParameterValueById = coreModel.setParameterValueById;
    const setParamFloat = coreModel.setParamFloat;
    const addParameterValueById = coreModel.addParameterValueById;

    try {
      if (typeof setParameterValueById === "function") {
        setParameterValueById.call(coreModel, id, value);
      } else if (typeof setParamFloat === "function") {
        setParamFloat.call(coreModel, id, value);
      } else if (typeof addParameterValueById === "function") {
        addParameterValueById.call(coreModel, id, value);
      }
    } catch {
      // Model parameter names vary by Cubism version; unknown parameters are ignored.
    }
  }

  private disposePixi() {
    if (this.app) {
      this.app.ticker.remove(this.update);
    }
    this.model?.destroy({ children: true });
    this.model = undefined;
    this.app?.destroy(true, { children: true, texture: true, baseTexture: true });
    this.app = undefined;
    if (this.host) {
      this.host.innerHTML = "";
    }
  }

  private clamp(value: number, min: number, max: number) {
    return Math.min(max, Math.max(min, value));
  }
}
