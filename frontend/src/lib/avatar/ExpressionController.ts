import { type Live2DModelInstance, setModelParameter } from "./ModelLoader";

export enum AvatarExpression {
  NEUTRAL = "neutral",
  HAPPY = "happy",
  SERIOUS = "serious",
  CONFUSED = "confused",
  SURPRISED = "surprised"
}

export interface EmotionParams {
  happiness?: number;
  seriousness?: number;
  confusion?: number;
  surprise?: number;
}

const EXPRESSION_NAMES: Record<AvatarExpression, string[]> = {
  [AvatarExpression.NEUTRAL]: ["neutral", "normal", "default", "Default"],
  [AvatarExpression.HAPPY]: ["happy", "smile", "Smile", "joy"],
  [AvatarExpression.SERIOUS]: ["serious", "angry", "focus", "normal"],
  [AvatarExpression.CONFUSED]: ["confused", "sad", "thinking", "question"],
  [AvatarExpression.SURPRISED]: ["surprised", "Surprised", "shock"]
};

const PARAMS = {
  browLY: ["ParamBrowLY", "PARAM_BROW_L_Y"],
  browRY: ["ParamBrowRY", "PARAM_BROW_R_Y"],
  browLX: ["ParamBrowLX", "PARAM_BROW_L_X"],
  browRX: ["ParamBrowRX", "PARAM_BROW_R_X"],
  browLForm: ["ParamBrowLForm", "PARAM_BROW_L_FORM"],
  browRForm: ["ParamBrowRForm", "PARAM_BROW_R_FORM"],
  eyeLOpen: ["ParamEyeLOpen", "PARAM_EYE_L_OPEN"],
  eyeROpen: ["ParamEyeROpen", "PARAM_EYE_R_OPEN"],
  mouthForm: ["ParamMouthForm", "PARAM_MOUTH_FORM"],
  mouthOpen: ["ParamMouthOpenY", "PARAM_MOUTH_OPEN_Y"],
  cheek: ["ParamCheek", "PARAM_CHEEK"]
};

export class ExpressionController {
  private model?: Live2DModelInstance;
  private activeExpression = AvatarExpression.NEUTRAL;
  private intensity = 1;

  attach(model: Live2DModelInstance) {
    this.model = model;
  }

  get expression() {
    return this.activeExpression;
  }

  async setExpression(expression: AvatarExpression, intensity = 1) {
    this.activeExpression = expression;
    this.intensity = this.clamp(intensity, 0, 1);
    const played = await this.playModelExpression(expression);
    this.applyProceduralExpression(expression, this.intensity);
    return played;
  }

  async setEmotion(params: EmotionParams) {
    const expression = this.pickExpression(params);
    const intensity = Math.max(
      params.happiness ?? 0,
      params.seriousness ?? 0,
      params.confusion ?? 0,
      params.surprise ?? 0,
      0.35
    );
    return this.setExpression(expression, intensity);
  }

  applyProceduralExpression(expression = this.activeExpression, intensity = this.intensity) {
    const i = this.clamp(intensity, 0, 1);

    if (expression === AvatarExpression.NEUTRAL) {
      setModelParameter(this.model, PARAMS.mouthForm, 0);
      setModelParameter(this.model, PARAMS.cheek, 0);
      setModelParameter(this.model, PARAMS.browLForm, 0);
      setModelParameter(this.model, PARAMS.browRForm, 0);
      return;
    }

    if (expression === AvatarExpression.HAPPY) {
      setModelParameter(this.model, PARAMS.mouthForm, 0.9 * i);
      setModelParameter(this.model, PARAMS.cheek, 0.65 * i);
      setModelParameter(this.model, PARAMS.eyeLOpen, 1 - 0.15 * i);
      setModelParameter(this.model, PARAMS.eyeROpen, 1 - 0.15 * i);
      setModelParameter(this.model, PARAMS.browLY, 0.3 * i);
      setModelParameter(this.model, PARAMS.browRY, 0.3 * i);
    }

    if (expression === AvatarExpression.SERIOUS) {
      setModelParameter(this.model, PARAMS.mouthForm, -0.35 * i);
      setModelParameter(this.model, PARAMS.browLForm, -0.55 * i);
      setModelParameter(this.model, PARAMS.browRForm, -0.55 * i);
      setModelParameter(this.model, PARAMS.browLY, -0.18 * i);
      setModelParameter(this.model, PARAMS.browRY, -0.18 * i);
    }

    if (expression === AvatarExpression.CONFUSED) {
      setModelParameter(this.model, PARAMS.mouthForm, -0.15 * i);
      setModelParameter(this.model, PARAMS.browLX, -0.45 * i);
      setModelParameter(this.model, PARAMS.browRX, 0.45 * i);
      setModelParameter(this.model, PARAMS.browLY, 0.2 * i);
      setModelParameter(this.model, PARAMS.browRY, -0.12 * i);
    }

    if (expression === AvatarExpression.SURPRISED) {
      setModelParameter(this.model, PARAMS.eyeLOpen, 1 + 0.45 * i);
      setModelParameter(this.model, PARAMS.eyeROpen, 1 + 0.45 * i);
      setModelParameter(this.model, PARAMS.mouthOpen, 0.35 * i);
      setModelParameter(this.model, PARAMS.mouthForm, 0.15 * i);
      setModelParameter(this.model, PARAMS.browLY, 0.65 * i);
      setModelParameter(this.model, PARAMS.browRY, 0.65 * i);
    }
  }

  private async playModelExpression(expression: AvatarExpression) {
    const model = this.model;
    if (!model?.expression) return false;

    for (const name of EXPRESSION_NAMES[expression]) {
      try {
        const ok = await model.expression(name);
        if (ok) return true;
      } catch {
        continue;
      }
    }

    return false;
  }

  private pickExpression(params: EmotionParams) {
    const scores: Array<[AvatarExpression, number]> = [
      [AvatarExpression.HAPPY, params.happiness ?? 0],
      [AvatarExpression.SERIOUS, params.seriousness ?? 0],
      [AvatarExpression.CONFUSED, params.confusion ?? 0],
      [AvatarExpression.SURPRISED, params.surprise ?? 0]
    ];
    scores.sort((a, b) => b[1] - a[1]);
    return scores[0][1] > 0.1 ? scores[0][0] : AvatarExpression.NEUTRAL;
  }

  private clamp(value: number, min: number, max: number) {
    return Math.min(max, Math.max(min, value));
  }

  dispose() {
    this.model = undefined;
  }
}
