export class LocalMediaController {
  private stream?: MediaStream;

  async requestMicrophone(): Promise<MediaStream> {
    this.stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
    return this.stream;
  }

  stop(): void {
    this.stream?.getTracks().forEach((track) => track.stop());
    this.stream = undefined;
  }
}

