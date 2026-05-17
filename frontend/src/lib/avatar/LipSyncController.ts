import { type Live2DModelInstance, setModelParameter } from "./ModelLoader";

export interface LipSyncControllerOptions {
  mouthOpenIds?: string[];
  sensitivity?: number;
  attack?: number;
  release?: number;
  fftSize?: number;
  smoothingTimeConstant?: number;
}

export interface LipSyncSnapshot {
  volume: number;
  mouthOpen: number;
  ready: boolean;
}

const DEFAULT_MOUTH_OPEN_IDS = ["ParamMouthOpenY", "PARAM_MOUTH_OPEN_Y"];

export class LipSyncController {
  private model?: Live2DModelInstance;
  private audioContext?: AudioContext;
  private analyzer?: AnalyserNode;
  private source?: MediaElementAudioSourceNode | MediaStreamAudioSourceNode;
  private output?: GainNode;
  private dataArray?: Uint8Array<ArrayBuffer>;
  private mouthOpen = 0;
  private volume = 0;
  private options: Required<LipSyncControllerOptions>;

  constructor(options: LipSyncControllerOptions = {}) {
    this.options = {
      mouthOpenIds: options.mouthOpenIds ?? DEFAULT_MOUTH_OPEN_IDS,
      sensitivity: options.sensitivity ?? 1.35,
      attack: options.attack ?? 0.5,
      release: options.release ?? 0.22,
      fftSize: options.fftSize ?? 256,
      smoothingTimeConstant: options.smoothingTimeConstant ?? 0.82
    };
  }

  attach(model: Live2DModelInstance) {
    this.model = model;
  }

  attachAnalyzer(analyzer: AnalyserNode) {
    this.disconnectAudioNodes(false);
    this.analyzer = analyzer;
    this.dataArray = new Uint8Array(analyzer.frequencyBinCount);
  }

  attachMediaElement(element: HTMLMediaElement, outputGain = 1) {
    this.disposeAudio();
    this.audioContext = new AudioContext();
    this.analyzer = this.audioContext.createAnalyser();
    this.configureAnalyzer(this.analyzer);
    this.source = this.audioContext.createMediaElementSource(element);
    this.output = this.audioContext.createGain();
    this.output.gain.value = outputGain;
    this.source.connect(this.analyzer);
    this.analyzer.connect(this.output);
    this.output.connect(this.audioContext.destination);
    this.dataArray = new Uint8Array(this.analyzer.frequencyBinCount);
  }

  attachMediaStream(stream: MediaStream) {
    this.disposeAudio();
    this.audioContext = new AudioContext();
    this.analyzer = this.audioContext.createAnalyser();
    this.configureAnalyzer(this.analyzer);
    this.source = this.audioContext.createMediaStreamSource(stream);
    this.output = this.audioContext.createGain();
    this.output.gain.value = 0;
    this.source.connect(this.analyzer);
    this.analyzer.connect(this.output);
    this.output.connect(this.audioContext.destination);
    this.dataArray = new Uint8Array(this.analyzer.frequencyBinCount);
  }

  async resume() {
    if (this.audioContext?.state === "suspended") {
      await this.audioContext.resume();
    }
  }

  setMouthOpen(value: number) {
    this.mouthOpen = this.clamp(value, 0, 1);
    setModelParameter(this.model, this.options.mouthOpenIds, this.mouthOpen);
  }

  update(deltaSeconds: number) {
    const target = this.analyzer ? this.computeMouthOpen() : 0;
    const rate = target > this.mouthOpen ? this.options.attack : this.options.release;
    const frameFactor = this.clamp(deltaSeconds * 60, 0.2, 2.5);
    this.mouthOpen += (target - this.mouthOpen) * rate * frameFactor;
    this.mouthOpen = this.clamp(this.mouthOpen, 0, 1);
    setModelParameter(this.model, this.options.mouthOpenIds, this.mouthOpen);
    return this.mouthOpen;
  }

  getSnapshot(): LipSyncSnapshot {
    return {
      volume: this.volume,
      mouthOpen: this.mouthOpen,
      ready: Boolean(this.analyzer)
    };
  }

  dispose() {
    this.disposeAudio();
    this.model = undefined;
    this.mouthOpen = 0;
    this.volume = 0;
  }

  private computeMouthOpen() {
    if (!this.analyzer) return 0;
    if (!this.dataArray || this.dataArray.length !== this.analyzer.frequencyBinCount) {
      this.dataArray = new Uint8Array(this.analyzer.frequencyBinCount);
    }

    this.analyzer.getByteFrequencyData(this.dataArray);
    let sum = 0;
    const lowFrequencyBins = Math.max(8, Math.floor(this.dataArray.length * 0.35));
    for (let index = 0; index < lowFrequencyBins; index += 1) {
      sum += this.dataArray[index];
    }

    const average = sum / Math.max(1, lowFrequencyBins);
    this.volume = average / 255;
    return this.clamp((average / 128) * this.options.sensitivity, 0, 1);
  }

  private configureAnalyzer(analyzer: AnalyserNode) {
    analyzer.fftSize = this.options.fftSize;
    analyzer.smoothingTimeConstant = this.options.smoothingTimeConstant;
  }

  private disconnectAudioNodes(closeContext = true) {
    this.source?.disconnect();
    this.output?.disconnect();
    if (this.output && this.analyzer) {
      this.analyzer.disconnect();
    }
    this.source = undefined;
    this.output = undefined;
    if (closeContext && this.audioContext && this.audioContext.state !== "closed") {
      void this.audioContext.close();
      this.audioContext = undefined;
    }
  }

  private disposeAudio() {
    this.disconnectAudioNodes(true);
    this.analyzer = undefined;
    this.dataArray = undefined;
  }

  private clamp(value: number, min: number, max: number) {
    return Math.min(max, Math.max(min, value));
  }
}
