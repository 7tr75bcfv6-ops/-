export type AvatarMotionState = "idle" | "speaking" | "listening" | "thinking";
export type AvatarRenderStatus = "idle" | "loading" | "ready" | "fallback" | "error";

export interface AvatarStateSnapshot {
  motion: AvatarMotionState;
  renderStatus: AvatarRenderStatus;
  mouthOpen: number;
  gazeX: number;
  gazeY: number;
  nod: number;
  error?: string;
  updatedAt: number;
}

export type AvatarStateListener = (snapshot: AvatarStateSnapshot) => void;

export const AVATAR_MOTION_LABELS: Record<AvatarMotionState, string> = {
  idle: "待机",
  speaking: "讲话",
  listening: "倾听",
  thinking: "思考"
};

export function createAvatarStateSnapshot(
  partial: Partial<AvatarStateSnapshot> = {}
): AvatarStateSnapshot {
  return {
    motion: "idle",
    renderStatus: "idle",
    mouthOpen: 0,
    gazeX: 0,
    gazeY: 0,
    nod: 0,
    updatedAt: Date.now(),
    ...partial
  };
}

export class AvatarStateStore {
  private snapshot: AvatarStateSnapshot;
  private listeners = new Set<AvatarStateListener>();

  constructor(initial?: Partial<AvatarStateSnapshot>) {
    this.snapshot = createAvatarStateSnapshot(initial);
  }

  getSnapshot() {
    return this.snapshot;
  }

  setState(partial: Partial<AvatarStateSnapshot>) {
    this.snapshot = {
      ...this.snapshot,
      ...partial,
      updatedAt: Date.now()
    };
    this.listeners.forEach((listener) => listener(this.snapshot));
  }

  setMotion(motion: AvatarMotionState) {
    this.setState({ motion });
  }

  setRenderStatus(renderStatus: AvatarRenderStatus, error?: string) {
    this.setState({ renderStatus, error });
  }

  subscribe(listener: AvatarStateListener) {
    this.listeners.add(listener);
    listener(this.snapshot);
    return () => {
      this.listeners.delete(listener);
    };
  }
}

export function mapAppStatusToAvatarState(options: {
  isPlaying: boolean;
  mode: "presentation" | "qa";
  currentStatus?: string;
  takeoverActive?: boolean;
}): AvatarMotionState {
  if (options.currentStatus === "summary" || options.currentStatus === "takeover" || options.takeoverActive) {
    return "thinking";
  }
  if (options.mode === "qa") {
    return "listening";
  }
  if (options.isPlaying) {
    return "speaking";
  }
  return "idle";
}
