import { Container } from "pixi.js";

export type Live2DCoreModelLike = {
  setParameterValueById?: (id: string, value: number, weight?: number) => void;
  addParameterValueById?: (id: string, value: number, weight?: number) => void;
  setParamFloat?: (id: string, value: number) => void;
  getParameterValueById?: (id: string) => number;
  getParamFloat?: (id: string) => number;
};

export type Live2DModelInstance = Container & {
  anchor?: { set: (x: number, y?: number) => void };
  focus?: (x: number, y: number, instant?: boolean) => void;
  motion?: (group: string, index?: number, priority?: number) => Promise<boolean>;
  expression?: (id?: number | string) => Promise<boolean>;
  stopMotions?: () => void;
  internalModel?: {
    coreModel?: Live2DCoreModelLike;
    settings?: {
      motions?: Record<string, unknown[]>;
      expressions?: Array<{ Name?: string; name?: string; File?: string; file?: string }>;
    };
  };
};

export interface ModelLoaderOptions {
  autoInteract?: boolean;
  idleMotionGroup?: string;
  motionPreload?: "ALL" | "IDLE" | "NONE";
  scale?: number;
}

export interface FitModelOptions {
  width: number;
  height: number;
  anchorX?: number;
  anchorY?: number;
  positionX?: number;
  positionY?: number;
  fitRatio?: number;
}

interface Live2DModule {
  Live2DModel: {
    from: (source: string, options?: Record<string, unknown>) => Promise<Live2DModelInstance>;
  };
}

export class ModelLoader {
  private currentModel?: Live2DModelInstance;

  async load(modelUrl: string, options: ModelLoaderOptions = {}): Promise<Live2DModelInstance> {
    this.validateModelUrl(modelUrl);
    this.destroy();

    const live2dModule = (await import("pixi-live2d-display-lipsyncpatch/cubism4")) as Live2DModule;
    const model = await live2dModule.Live2DModel.from(modelUrl, {
      autoInteract: options.autoInteract ?? false,
      idleMotionGroup: options.idleMotionGroup ?? "Idle",
      motionPreload: options.motionPreload ?? "IDLE"
    });

    if (options.scale) {
      model.scale.set(options.scale);
    }

    this.currentModel = model;
    return model;
  }

  get model() {
    return this.currentModel;
  }

  fitModel(model: Live2DModelInstance, options: FitModelOptions) {
    const anchorX = options.anchorX ?? 0.5;
    const anchorY = options.anchorY ?? 0.5;
    model.anchor?.set(anchorX, anchorY);

    const modelWidth = Math.max(model.width || 1, 1);
    const modelHeight = Math.max(model.height || 1, 1);
    const fitRatio = options.fitRatio ?? 0.9;
    const scale = Math.min(options.width / modelWidth, options.height / modelHeight) * fitRatio;
    model.scale.set(Number.isFinite(scale) && scale > 0 ? scale : 1);

    model.position.set(
      options.positionX ?? options.width / 2,
      options.positionY ?? options.height * 0.86
    );
  }

  destroy() {
    this.currentModel?.destroy({ children: true });
    this.currentModel = undefined;
  }

  private validateModelUrl(modelUrl: string) {
    if (!modelUrl.trim()) {
      throw new Error("Live2D model URL cannot be empty.");
    }
    if (!/\.json($|\?)/i.test(modelUrl)) {
      throw new Error("Live2D model URL must point to a model3.json compatible file.");
    }
  }
}

export function setModelParameter(
  model: Live2DModelInstance | undefined,
  ids: string | string[],
  value: number,
  weight = 1
) {
  const coreModel = model?.internalModel?.coreModel;
  if (!coreModel) return;

  const normalizedIds = Array.isArray(ids) ? ids : [ids];
  const used = new Set<string>();
  normalizedIds.forEach((id) => {
    if (!id || used.has(id)) return;
    used.add(id);
    try {
      if (typeof coreModel.setParameterValueById === "function") {
        coreModel.setParameterValueById(id, value, weight);
      } else if (typeof coreModel.setParamFloat === "function") {
        coreModel.setParamFloat(id, value);
      } else if (typeof coreModel.addParameterValueById === "function") {
        coreModel.addParameterValueById(id, value, weight);
      }
    } catch {
      // Different Live2D models use different parameter IDs; missing IDs are safe to ignore.
    }
  });
}

export function getModelParameter(model: Live2DModelInstance | undefined, ids: string | string[]) {
  const coreModel = model?.internalModel?.coreModel;
  if (!coreModel) return 0;
  const normalizedIds = Array.isArray(ids) ? ids : [ids];

  for (const id of normalizedIds) {
    try {
      if (typeof coreModel.getParameterValueById === "function") {
        return coreModel.getParameterValueById(id);
      }
      if (typeof coreModel.getParamFloat === "function") {
        return coreModel.getParamFloat(id);
      }
    } catch {
      continue;
    }
  }

  return 0;
}
