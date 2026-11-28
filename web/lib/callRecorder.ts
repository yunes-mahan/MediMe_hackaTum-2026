import { CallCompositor, type CallScene } from "@/lib/callCompositor";

/**
 * Records the call in the browser: both voices mixed, and optionally a video of
 * the call (interviewer tile + your camera, see CallCompositor). The result is a
 * local blob URL, never uploaded.
 */

/** Longest recording kept in memory (~10 MB per minute of video). */
const MAX_RECORDING_MS = 60 * 60 * 1000;

export type Recording = {
  url: string;
  mimeType: string;
  kind: "audio" | "video";
  /** Stopped at MAX_RECORDING_MS while the call went on. */
  truncated: boolean;
};

// MP4 plays everywhere; current Chrome/Edge can record it. Otherwise WebM.
const VIDEO_TYPES = [
  "video/mp4;codecs=avc1,mp4a.40.2",
  "video/mp4",
  "video/webm;codecs=vp9,opus",
  "video/webm;codecs=vp8,opus",
  "video/webm",
];

export class CallRecorder {
  private ctx: AudioContext;
  private dest: MediaStreamAudioDestinationNode;
  private recorder: MediaRecorder | null = null;
  private chunks: Blob[] = [];
  private streamIds = new Set<string>();
  private compositor: CallCompositor | null = null;
  private limitTimer: ReturnType<typeof setTimeout> | null = null;
  private truncated = false;

  /**
   * Null when the browser can't record; the call must still work without it.
   * With `video`, the call is also recorded as a video.
   */
  static create(video: CallScene | null = null): CallRecorder | null {
    if (typeof AudioContext === "undefined" || typeof MediaRecorder === "undefined") {
      return null;
    }
    return new CallRecorder(video);
  }

  private constructor(video: CallScene | null) {
    this.ctx = new AudioContext();
    this.dest = this.ctx.createMediaStreamDestination();
    if (video) {
      try {
        this.compositor = new CallCompositor(video);
      } catch {
        this.compositor = null; // fall back to audio only
      }
    }
  }

  get kind(): "audio" | "video" {
    return this.compositor ? "video" : "audio";
  }

  /** Mix a stream's audio into the recording. Not routed to the speakers. */
  addStream(stream: MediaStream) {
    if (this.streamIds.has(stream.id)) return;
    this.streamIds.add(stream.id);
    this.ctx.createMediaStreamSource(stream).connect(this.dest);
  }

  start() {
    void this.ctx.resume();
    let stream = this.dest.stream;
    let options: MediaRecorderOptions = {};
    if (this.compositor) {
      this.compositor.start();
      stream = new MediaStream([
        ...this.compositor.captureStream().getVideoTracks(),
        ...this.dest.stream.getAudioTracks(),
      ]);
      const mimeType = VIDEO_TYPES.find((t) => MediaRecorder.isTypeSupported(t));
      options = { mimeType, videoBitsPerSecond: 1_200_000, audioBitsPerSecond: 96_000 };
    }
    const recorder = new MediaRecorder(stream, options);
    recorder.ondataavailable = (e) => {
      if (e.data.size > 0) this.chunks.push(e.data);
    };
    // Timeslice: flush data every second instead of holding it all in the encoder.
    recorder.start(1000);
    this.recorder = recorder;
    this.limitTimer = setTimeout(() => {
      this.truncated = true;
      if (recorder.state === "recording") recorder.stop();
      this.compositor?.stop();
    }, MAX_RECORDING_MS);
  }

  /** Stop and return the recording (caller must revoke its URL), or null if nothing was recorded. */
  stop(): Promise<Recording | null> {
    return new Promise((resolve) => {
      if (this.limitTimer) clearTimeout(this.limitTimer);
      const recorder = this.recorder;
      const finish = () => {
        this.compositor?.stop();
        void this.ctx.close();
        if (this.chunks.length === 0) {
          resolve(null);
          return;
        }
        const mimeType = recorder?.mimeType || (this.compositor ? "video/webm" : "audio/webm");
        resolve({
          url: URL.createObjectURL(new Blob(this.chunks, { type: mimeType })),
          mimeType,
          kind: this.kind,
          truncated: this.truncated,
        });
      };
      if (!recorder || recorder.state === "inactive") {
        finish();
        return;
      }
      recorder.onstop = finish;
      recorder.stop();
    });
  }
}
