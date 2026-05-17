import { type Live2DModelInstance, setModelParameter } from "./ModelLoader";

export enum AvatarMotion {
  IDLE = "idle",
  TALK = "talk",
  LISTEN = "listen",
  THINK = "think",
  GREETING = "greeting",
  POINTING = "pointing",
  NOD = "nod",
  SHAKE_HEAD = "shake"
}

export enum MotionPriority {
  IDLE = 1,
  NORMAL = 2,
  FORCE = 3
}

export interface MotionControllerOptions {
  defaultMotion?: AvatarMotion;
  autoProceduralMotion?: boolean;
}

const MOTION_GROUPS: Record<AvatarMotion, string[]> = {
  [AvatarMotion.IDLE]: ["Idle", "idle", "Base", "base"],
  [AvatarMotion.TALK]: ["Talk", "Speaking", "tap_body", "TapBody", "Motion"],
  [AvatarMotion.LISTEN]: ["Listen", "Listening", "Nod", "Idle", "idle"],
  [AvatarMotion.THINK]: ["Think", "Thinking", "TapHead", "tap_head", "Idle"],
  [AvatarMotion.GREETING]: ["Greeting", "Greet", "Wave", "TapBody"],
  [AvatarMotion.POINTING]: ["Pointing", "Point", "TapBody"],
  [AvatarMotion.NOD]: ["Nod", "Agree", "Listening"],
  [AvatarMotion.SHAKE_HEAD]: ["Shake", "Disagree", "No"]
};

const PARAMS = {
  angleX: ["ParamAngleX", "PARAM_ANGLE_X"],
  angleY: ["ParamAngleY", "PARAM_ANGLE_Y"],
  angleZ: ["ParamAngleZ", "PARAM_ANGLE_Z"],
  bodyX: ["ParamBodyAngleX", "PARAM_BODY_ANGLE_X"],
  bodyY: ["ParamBodyAngleY", "PARAM_BODY_ANGLE_Y"],
  breath: ["ParamBreath", "PARAM_BREATH"],
  armLeft: ["ParamArmLA", "ParamArmLeft", "PARAM_ARM_L_A"],
  armRight: ["ParamArmRA", "ParamArmRight", "PARAM_ARM_R_A"]
};

export class MotionController {
  private model?: Live2DModelInstance;
  private activeMotion: AvatarMotion;
  private requestedMotion?: AvatarMotion;
  private elapsed = 0;
  private autoProceduralMotion: boolean;

  constructor(options: MotionControllerOptions = {}) {
    this.activeMotion = options.defaultMotion ?? AvatarMotion.IDLE;
    this.autoProceduralMotion = options.autoProceduralMotion ?? true;
  }

  attach(model: Live2DModelInstance) {
    this.model = model;
  }

  get motion() {
    return this.activeMotion;
  }

  async play(motion: AvatarMotion, priority = MotionPriority.NORMAL) {
    this.requestedMotion = motion;
    this.activeMotion = motion;
    this.elapsed = 0;

    const model = this.model;
    if (!model) return false;
    model.stopMotions?.();

    for (const group of MOTION_GROUPS[motion]) {
      try {
        const ok = await model.motion?.(group, undefined, priority);
        if (ok) return true;
      } catch {
        continue;
      }
    }

    return false;
  }

  stop() {
    this.model?.stopMotions?.();
    this.requestedMotion = undefined;
  }

  update(deltaSeconds: number) {
    if (!this.autoProceduralMotion) return;
    this.elapsed += deltaSeconds;
    const t = this.elapsed;
    const breathing = 0.5 + Math.sin(t * 2.1) * 0.25;
    const sway = Math.sin(t * 1.25);

    setModelParameter(this.model, PARAMS.breath, breathing);
    setModelParameter(this.model, PARAMS.angleZ, sway * 1.5);
    setModelParameter(this.model, PARAMS.bodyX, sway * 1.8);

    if (this.activeMotion === AvatarMotion.LISTEN || this.activeMotion === AvatarMotion.NOD) {
      const nod = Math.max(0, Math.sin(t * 4.2)) * 8;
      setModelParameter(this.model, PARAMS.angleY, nod);
      setModelParameter(this.model, PARAMS.bodyY, nod * 0.35);
    }

    if (this.activeMotion === AvatarMotion.THINK) {
      setModelParameter(this.model, PARAMS.angleY, -8);
      setModelParameter(this.model, PARAMS.angleX, -4 + Math.sin(t * 0.9) * 2);
      setModelParameter(this.model, PARAMS.armLeft, 0.8);
      setModelParameter(this.model, PARAMS.armRight, 0.25);
    } else {
      setModelParameter(this.model, PARAMS.armLeft, 0);
      setModelParameter(this.model, PARAMS.armRight, 0);
    }

    if (this.activeMotion === AvatarMotion.POINTING) {
      setModelParameter(this.model, PARAMS.armRight, 1);
      setModelParameter(this.model, PARAMS.bodyX, 6 + sway * 1.5);
    }

    if (this.activeMotion === AvatarMotion.GREETING) {
      setModelParameter(this.model, PARAMS.armRight, 0.65 + Math.sin(t * 7) * 0.25);
      setModelParameter(this.model, PARAMS.angleZ, Math.sin(t * 3) * 3);
    }

    if (this.activeMotion === AvatarMotion.SHAKE_HEAD) {
      setModelParameter(this.model, PARAMS.angleX, Math.sin(t * 6.6) * 14);
      setModelParameter(this.model, PARAMS.bodyX, Math.sin(t * 6.6) * 3);
    }
  }

  hasMotionGroup(motion: AvatarMotion) {
    const settingsMotions = this.model?.internalModel?.settings?.motions;
    if (!settingsMotions) return false;
    return MOTION_GROUPS[motion].some((group) => Boolean(settingsMotions[group]));
  }

  dispose() {
    this.stop();
    this.model = undefined;
  }
}
