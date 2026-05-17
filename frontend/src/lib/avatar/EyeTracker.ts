import { type Live2DModelInstance, setModelParameter } from "./ModelLoader";

export interface EyeTrackerOptions {
  smoothing?: number;
  eyeRange?: number;
  headRangeX?: number;
  headRangeY?: number;
  bodyRange?: number;
}

export interface LookTarget {
  x: number;
  y: number;
  instant?: boolean;
}

const PARAMS = {
  eyeX: ["ParamEyeBallX", "PARAM_EYE_BALL_X"],
  eyeY: ["ParamEyeBallY", "PARAM_EYE_BALL_Y"],
  angleX: ["ParamAngleX", "PARAM_ANGLE_X"],
  angleY: ["ParamAngleY", "PARAM_ANGLE_Y"],
  bodyX: ["ParamBodyAngleX", "PARAM_BODY_ANGLE_X"]
};

export class EyeTracker {
  private model?: Live2DModelInstance;
  private target = { x: 0, y: 0 };
  private current = { x: 0, y: 0 };
  private options: Required<EyeTrackerOptions>;

  constructor(options: EyeTrackerOptions = {}) {
    this.options = {
      smoothing: options.smoothing ?? 0.18,
      eyeRange: options.eyeRange ?? 0.85,
      headRangeX: options.headRangeX ?? 22,
      headRangeY: options.headRangeY ?? 14,
      bodyRange: options.bodyRange ?? 5
    };
  }

  attach(model: Live2DModelInstance) {
    this.model = model;
  }

  lookAtNormalized(x: number, y: number, instant = false) {
    this.target.x = this.clamp(x, -1, 1);
    this.target.y = this.clamp(y, -1, 1);
    if (instant) {
      this.current = { ...this.target };
      this.apply();
    }
  }

  lookAtClientPoint(clientX: number, clientY: number, bounds: DOMRect, instant = false) {
    const x = ((clientX - bounds.left) / Math.max(1, bounds.width) - 0.5) * 2;
    const y = ((clientY - bounds.top) / Math.max(1, bounds.height) - 0.5) * -2;
    this.lookAtNormalized(x, y, instant);
  }

  lookAtElementPoint(element: HTMLElement, clientX: number, clientY: number, instant = false) {
    this.lookAtClientPoint(clientX, clientY, element.getBoundingClientRect(), instant);
  }

  reset(instant = false) {
    this.lookAtNormalized(0, 0, instant);
  }

  update(deltaSeconds: number) {
    const factor = this.clamp(this.options.smoothing * deltaSeconds * 60, 0.01, 1);
    this.current.x += (this.target.x - this.current.x) * factor;
    this.current.y += (this.target.y - this.current.y) * factor;
    this.apply();
    return { ...this.current };
  }

  getSnapshot() {
    return {
      currentX: this.current.x,
      currentY: this.current.y,
      targetX: this.target.x,
      targetY: this.target.y
    };
  }

  dispose() {
    this.model = undefined;
  }

  private apply() {
    this.model?.focus?.(this.current.x, this.current.y);
    setModelParameter(this.model, PARAMS.eyeX, this.current.x * this.options.eyeRange);
    setModelParameter(this.model, PARAMS.eyeY, this.current.y * this.options.eyeRange);
    setModelParameter(this.model, PARAMS.angleX, this.current.x * this.options.headRangeX);
    setModelParameter(this.model, PARAMS.angleY, this.current.y * this.options.headRangeY);
    setModelParameter(this.model, PARAMS.bodyX, this.current.x * this.options.bodyRange);
  }

  private clamp(value: number, min: number, max: number) {
    return Math.min(max, Math.max(min, value));
  }
}
