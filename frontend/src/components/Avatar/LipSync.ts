export interface LipSyncConfig {
  audioAnalyzer: AnalyserNode;
  mouthOpenId: string;
  sensitivity: number;
}

export interface LipSyncOptions {
  mouthOpenId?: string;
  sensitivity?: number;
  fftSize?: number;
  smoothingTimeConstant?: number;
  outputGain?: number;
}

export const DEFAULT_MOUTH_OPEN_ID = "ParamMouthOpenY";

export const updateLipSync = (config: LipSyncConfig) => {
  const dataArray = new Uint8Array(config.audioAnalyzer.frequencyBinCount);
  config.audioAnalyzer.getByteFrequencyData(dataArray);

  const average = dataArray.reduce((a, b) => a + b, 0) / Math.max(1, dataArray.length);
  const mouthOpen = Math.min((average / 128) * config.sensitivity, 1);

  return mouthOpen;
};

export class LipSync {
  readonly mouthOpenId: string;
  readonly sensitivity: number;
  private audioContext?: AudioContext;
  private analyzer?: AnalyserNode;
  private source?: MediaElementAudioSourceNode | MediaStreamAudioSourceNode;
  private output?: GainNode;
  private smoothedValue = 0;

  constructor(options: LipSyncOptions = {}) {
    this.mouthOpenId = options.mouthOpenId ?? DEFAULT_MOUTH_OPEN_ID;
    this.sensitivity = options.sensitivity ?? 1.35;
  }

  get ready() {
    return Boolean(this.analyzer);
  }

  getAnalyzer() {
    return this.analyzer;
  }

  attachAnalyzer(analyzer: AnalyserNode) {
    this.analyzer = analyzer;
  }

  attachMediaElement(element: HTMLMediaElement, options: LipSyncOptions = {}) {
    this.dispose();
    this.audioContext = new AudioContext();
    this.analyzer = this.audioContext.createAnalyser();
    this.analyzer.fftSize = options.fftSize ?? 256;
    this.analyzer.smoothingTimeConstant = options.smoothingTimeConstant ?? 0.82;
    this.output = this.audioContext.createGain();
    this.output.gain.value = options.outputGain ?? 1;
    this.source = this.audioContext.createMediaElementSource(element);
    this.source.connect(this.analyzer);
    this.analyzer.connect(this.output);
    this.output.connect(this.audioContext.destination);
  }

  attachMediaStream(stream: MediaStream, options: LipSyncOptions = {}) {
    this.dispose();
    this.audioContext = new AudioContext();
    this.analyzer = this.audioContext.createAnalyser();
    this.analyzer.fftSize = options.fftSize ?? 256;
    this.analyzer.smoothingTimeConstant = options.smoothingTimeConstant ?? 0.82;
    this.output = this.audioContext.createGain();
    this.output.gain.value = 0;
    this.source = this.audioContext.createMediaStreamSource(stream);
    this.source.connect(this.analyzer);
    this.analyzer.connect(this.output);
    this.output.connect(this.audioContext.destination);
  }

  async resume() {
    if (this.audioContext?.state === "suspended") {
      await this.audioContext.resume();
    }
  }

  update(delta = 1) {
    if (!this.analyzer) {
      this.smoothedValue = Math.max(0, this.smoothedValue - 0.08 * delta);
      return this.smoothedValue;
    }

    const nextValue = updateLipSync({
      audioAnalyzer: this.analyzer,
      mouthOpenId: this.mouthOpenId,
      sensitivity: this.sensitivity
    });
    const smoothing = nextValue > this.smoothedValue ? 0.48 : 0.2;
    this.smoothedValue += (nextValue - this.smoothedValue) * smoothing;
    return Math.min(1, Math.max(0, this.smoothedValue));
  }

  dispose() {
    this.source?.disconnect();
    this.output?.disconnect();
    this.analyzer?.disconnect();
    if (this.audioContext && this.audioContext.state !== "closed") {
      void this.audioContext.close();
    }
    this.audioContext = undefined;
    this.analyzer = undefined;
    this.source = undefined;
    this.output = undefined;
    this.smoothedValue = 0;
  }
}
