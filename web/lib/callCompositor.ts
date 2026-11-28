/**
 * Draws the call (patient tile + your camera, with speaking rings and names)
 * onto a hidden canvas, so it can be recorded as a video. Only the call is
 * captured, never the rest of the screen. Browser-only: nothing is uploaded.
 */

export const VIDEO_WIDTH = 960;
export const VIDEO_HEIGHT = 540;
const FPS = 24;

export type CallScene = {
  patientName: string;
  /** Portrait URL of the patient; initials when null. */
  portrait: string | null;
  /** Read every frame, so toggling camera / speaking shows up live. */
  getCameraStream: () => MediaStream | null;
  isPatientSpeaking: () => boolean;
  /** The examination image the patient is showing, drawn in their tile; null otherwise. */
  getShownImage?: () => { url: string; title: string } | null;
  isUserSpeaking: () => boolean;
};

function initials(name: string): string {
  const parts = name.split(/\s+/).filter(Boolean);
  return ((parts[0]?.[0] ?? "") + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase() || "?";
}

export class CallCompositor {
  readonly canvas: HTMLCanvasElement;
  private ctx: CanvasRenderingContext2D;
  private camera: HTMLVideoElement;
  private cameraStream: MediaStream | null = null;
  private timer: ReturnType<typeof setInterval> | null = null;
  private portrait: HTMLImageElement | null = null;
  private shown: { url: string; img: HTMLImageElement } | null = null;

  constructor(private scene: CallScene) {
    this.canvas = document.createElement("canvas");
    this.canvas.width = VIDEO_WIDTH;
    this.canvas.height = VIDEO_HEIGHT;
    const ctx = this.canvas.getContext("2d");
    if (!ctx) throw new Error("Canvas 2D is not available");
    this.ctx = ctx;
    this.camera = document.createElement("video");
    this.camera.muted = true;
    this.camera.playsInline = true;
    if (scene.portrait) {
      const img = new Image();
      img.src = scene.portrait;
      this.portrait = img;
    }
  }

  /** Video track of the composed call. */
  captureStream(): MediaStream {
    return this.canvas.captureStream(FPS);
  }

  start() {
    // setInterval, not requestAnimationFrame: rAF pauses in background tabs,
    // which would freeze the recording if the user switches tabs.
    this.timer = setInterval(() => this.draw(), 1000 / FPS);
    this.draw();
  }

  stop() {
    if (this.timer) clearInterval(this.timer);
    this.timer = null;
    this.camera.srcObject = null;
  }

  private draw() {
    const { ctx } = this;
    const pad = 16;
    const tileW = (VIDEO_WIDTH - pad * 3) / 2;
    const tileH = VIDEO_HEIGHT - pad * 2;

    ctx.fillStyle = "#020617"; // slate-950, like the call screen
    ctx.fillRect(0, 0, VIDEO_WIDTH, VIDEO_HEIGHT);

    const finding = this.scene.getShownImage?.() ?? null;
    if (finding && this.shown?.url !== finding.url) {
      const img = new Image();
      img.src = finding.url;
      this.shown = { url: finding.url, img };
    }
    if (finding && this.shown && this.shown.img.complete && this.shown.img.naturalWidth > 0) {
      this.drawImageTile(pad, pad, tileW, tileH, this.shown.img, `${this.scene.patientName}: ${finding.title}`);
    } else {
      this.drawAvatarTile(pad, pad, tileW, tileH, this.scene.patientName, this.scene.isPatientSpeaking(), this.portrait);
    }

    const stream = this.scene.getCameraStream();
    if (stream !== this.cameraStream) {
      this.cameraStream = stream;
      this.camera.srcObject = stream;
      if (stream) void this.camera.play().catch(() => {});
    }
    const x = pad * 2 + tileW;
    if (stream && this.camera.readyState >= 2) {
      this.drawCameraTile(x, pad, tileW, tileH, this.scene.isUserSpeaking());
    } else {
      this.drawAvatarTile(x, pad, tileW, tileH, "You", this.scene.isUserSpeaking());
    }
  }

  private tileFrame(x: number, y: number, w: number, h: number, speaking: boolean) {
    const { ctx } = this;
    ctx.fillStyle = "#1e293b"; // slate-800
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, 14);
    ctx.fill();
    if (speaking) {
      ctx.strokeStyle = "#34d399"; // emerald-400
      ctx.lineWidth = 4;
      ctx.stroke();
    }
  }

  private drawAvatarTile(
    x: number,
    y: number,
    w: number,
    h: number,
    name: string,
    speaking: boolean,
    portrait: HTMLImageElement | null = null,
  ) {
    const { ctx } = this;
    this.tileFrame(x, y, w, h, speaking);
    const cx = x + w / 2;
    const cy = y + h / 2 - 10;
    const r = portrait ? 110 : 56;
    if (speaking) {
      ctx.beginPath();
      ctx.arc(cx, cy, r + 10, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(52, 211, 153, 0.35)";
      ctx.fill();
    }
    if (portrait && portrait.complete && portrait.naturalWidth > 0) {
      ctx.save();
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.clip();
      ctx.drawImage(portrait, cx - r, cy - r, r * 2, r * 2);
      ctx.restore();
    } else {
      ctx.beginPath();
      ctx.arc(cx, cy, 56, 0, Math.PI * 2);
      ctx.fillStyle = "#475569"; // slate-600
      ctx.fill();
      ctx.fillStyle = "#ffffff";
      ctx.font = "600 40px system-ui, sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(initials(name), cx, cy + 1);
    }
    this.nameLabel(x, y, h, name);
  }

  private drawImageTile(x: number, y: number, w: number, h: number, img: HTMLImageElement, label: string) {
    const { ctx } = this;
    this.tileFrame(x, y, w, h, false);
    // Contain-fit: the whole finding stays visible.
    const scale = Math.min((w - 20) / img.naturalWidth, (h - 60) / img.naturalHeight);
    const dw = img.naturalWidth * scale;
    const dh = img.naturalHeight * scale;
    ctx.drawImage(img, x + (w - dw) / 2, y + 10 + (h - 60 - dh) / 2, dw, dh);
    this.nameLabel(x, y, h, label);
  }

  private drawCameraTile(x: number, y: number, w: number, h: number, speaking: boolean) {
    const { ctx, camera } = this;
    this.tileFrame(x, y, w, h, false);
    // Cover-fit the camera into the tile, mirrored like the on-screen self-view.
    const scale = Math.max(w / camera.videoWidth, h / camera.videoHeight);
    const dw = camera.videoWidth * scale;
    const dh = camera.videoHeight * scale;
    ctx.save();
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, 14);
    ctx.clip();
    ctx.translate(x + w, y);
    ctx.scale(-1, 1);
    ctx.drawImage(camera, (w - dw) / 2, (h - dh) / 2, dw, dh);
    ctx.restore();
    if (speaking) {
      ctx.beginPath();
      ctx.roundRect(x, y, w, h, 14);
      ctx.strokeStyle = "#34d399";
      ctx.lineWidth = 4;
      ctx.stroke();
    }
    this.nameLabel(x, y, h, "You");
  }

  private nameLabel(x: number, y: number, h: number, name: string) {
    const { ctx } = this;
    ctx.font = "500 16px system-ui, sans-serif";
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    const width = ctx.measureText(name).width + 16;
    ctx.fillStyle = "rgba(0, 0, 0, 0.6)";
    ctx.beginPath();
    ctx.roundRect(x + 10, y + h - 38, width, 26, 6);
    ctx.fill();
    ctx.fillStyle = "#ffffff";
    ctx.fillText(name, x + 18, y + h - 25);
  }
}
