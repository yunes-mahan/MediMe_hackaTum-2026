/**
 * 3D avatars for the live call (TalkingHead, three.js). The case names an avatar (simulation.avatar);
 * its files live in web/public/avatars/<name>/.
 */

export type AvatarConfig = {
  url: string;
  body: "M" | "F";
  /** TalkingHead per-model tuning (bones, resting face). */
  retarget?: Record<string, unknown>;
  baseline?: Record<string, number>;
  /** Material name -> replacement colour texture (recoloured for the patient). */
  textures?: Record<string, string>;
  /** How much the hands move while talking: chance per move (0-1) and pause between moves in ms. */
  hands?: { chance: number; everyMs: [number, number] };
};

export const AVATARS: Record<string, AvatarConfig> = {
  brandt: {
    url: "/avatars/brandt/avatar.glb",
    body: "M",
    // Tuning for this Avatar SDK model, from the TalkingHead example site config.
    retarget: {
      Neck: { z: -0.01, rx: -0.15 },
      Neck1: { z: -0.01, rx: -0.15 },
      Neck2: { z: -0.01, rx: -0.15 },
      LeftShoulder: { rz: -0.3 },
      RightShoulder: { rz: 0.3 },
      scaleToEyesLevel: 1.0,
      origin: { y: -0.1 },
    },
    baseline: { headRotateX: -0.04, eyeBlinkLeft: 0.05, eyeBlinkRight: 0.05 },
    textures: { AvatarHead: "/avatars/brandt/head.jpg", outfit_top: "/avatars/brandt/top.jpg" },
    // A Neapolitan who talks with his hands.
    hands: { chance: 0.9, everyMs: [1200, 2600] },
  },
};

export const MOODS = [
  "neutral", "happy", "relieved", "irritated", "angry", "defensive", "skeptical",
  "shy", "worried", "sad", "fear", "pain", "tired", "disgust",
] as const;
export type Mood = (typeof MOODS)[number];

type MoodFace = {
  /** TalkingHead mood whose idle animations (head, pose, blinking) are reused. */
  from: "neutral" | "happy" | "angry" | "sad" | "fear" | "disgust";
  /** ARKit face shapes plus head tilt and gaze (headRotateX > 0 looks down, eyesLookDown). */
  baseline?: Record<string, number>;
  /** How much the patient looks at the doctor: [while listening, while speaking]. */
  eyeContact: [number, number];
  /** Faster, deeper breathing (breathless). */
  breathing?: { delay: number; dt: number[]; vs: { chestInhale: number[] } };
};

/**
 * The moods, stronger and more varied than TalkingHead's own six. Values were tuned on the Brandt model in
 * the admin avatar preview; the avatar's own resting tilt (headRotateX -0.04) is included where a mood sets it.
 */
export const MOOD_FACES: Record<Mood, MoodFace> = {
  neutral: { from: "neutral", eyeContact: [0.6, 0.85] },
  happy: { from: "happy", eyeContact: [0.7, 0.9] },
  relieved: {
    from: "neutral",
    baseline: { mouthSmileLeft: 0.35, mouthSmileRight: 0.35, browInnerUp: 0.25, eyeSquintLeft: 0.25, eyeSquintRight: 0.25,
      cheekSquintLeft: 0.2, cheekSquintRight: 0.2, eyesLookDown: 0.05 },
    eyeContact: [0.7, 0.9],
  },
  irritated: {
    from: "angry",
    baseline: { browDownLeft: 0.45, browDownRight: 0.45, mouthPressLeft: 0.45, mouthPressRight: 0.45, noseSneerLeft: 0.2,
      noseSneerRight: 0.2, eyeSquintLeft: 0.3, eyeSquintRight: 0.3, mouthFrownLeft: 0.25, mouthFrownRight: 0.25,
      handFistLeft: 0, handFistRight: 0, jawForward: 0.1, mouthRollLower: 0, mouthShrugLower: 0 },
    eyeContact: [0.5, 0.8],
  },
  angry: {
    from: "angry",
    // A glare: brows hard down, eyes open (squinting reads as pain), mouth tight.
    baseline: { browDownLeft: 0.9, browDownRight: 0.9, noseSneerLeft: 0.45, noseSneerRight: 0.45, eyeSquintLeft: 0.05,
      eyeSquintRight: 0.05, eyeWideLeft: 0.15, eyeWideRight: 0.15, mouthPressLeft: 0.4, mouthPressRight: 0.4,
      mouthFrownLeft: 0.6, mouthFrownRight: 0.6, mouthUpperUpLeft: 0.15, mouthUpperUpRight: 0.15, jawForward: 0.25,
      headRotateX: -0.07 },
    eyeContact: [0.85, 0.95],
  },
  defensive: {
    from: "neutral",
    baseline: { headRotateX: -0.12, browDownLeft: 0.3, browDownRight: 0.3, mouthPressLeft: 0.55, mouthPressRight: 0.55,
      jawForward: 0.15, eyeSquintLeft: 0.2, eyeSquintRight: 0.2, mouthRollLower: 0.2, eyesLookDown: 0 },
    eyeContact: [0.7, 0.9],
  },
  skeptical: {
    from: "neutral",
    baseline: { browOuterUpLeft: 0.75, browInnerUp: 0.2, browDownRight: 0.55, eyeSquintRight: 0.45, mouthLeft: 0.4,
      mouthPressLeft: 0.35, mouthPressRight: 0.2, mouthSmileLeft: 0.15, headRotateZ: 0.08, headRotateX: -0.06 },
    eyeContact: [0.7, 0.85],
  },
  shy: {
    from: "neutral",
    // Head down and turned away, eyes down, a small awkward smile.
    baseline: { headRotateX: 0.2, headRotateY: 0.18, headRotateZ: -0.05, eyesLookDown: 0.65, mouthSmileLeft: 0.3,
      mouthSmileRight: 0.15, mouthRollLower: 0.3, mouthPressLeft: 0.2, mouthPressRight: 0.2, browInnerUp: 0.12,
      cheekSquintLeft: 0.2, cheekSquintRight: 0.1 },
    eyeContact: [0.1, 0.3],
  },
  worried: {
    from: "neutral",
    baseline: { browInnerUp: 0.8, browDownLeft: 0.15, browDownRight: 0.15, eyeWideLeft: 0.25, eyeWideRight: 0.25,
      mouthStretchLeft: 0.35, mouthStretchRight: 0.35, mouthPressLeft: 0.2, mouthPressRight: 0.2, mouthFrownLeft: 0.25,
      mouthFrownRight: 0.25 },
    eyeContact: [0.4, 0.6],
  },
  sad: { from: "sad", baseline: { eyesLookDown: 0.35, headRotateX: 0.06 }, eyeContact: [0.25, 0.5] },
  fear: { from: "fear", eyeContact: [0.6, 0.7] },
  pain: {
    from: "neutral",
    baseline: { browDownLeft: 0.6, browDownRight: 0.6, browInnerUp: 0.5, eyeSquintLeft: 0.7, eyeSquintRight: 0.7,
      eyeBlinkLeft: 0.3, eyeBlinkRight: 0.3, noseSneerLeft: 0.45, noseSneerRight: 0.45, mouthStretchLeft: 0.55,
      mouthStretchRight: 0.55, mouthUpperUpLeft: 0.3, mouthUpperUpRight: 0.3 },
    eyeContact: [0.3, 0.6],
  },
  tired: {
    from: "neutral",
    baseline: { eyeBlinkLeft: 0.35, eyeBlinkRight: 0.35, browInnerUp: 0.3, jawOpen: 0.08, mouthFunnel: 0.1,
      eyesLookDown: 0.2, headRotateX: 0.05 },
    eyeContact: [0.4, 0.7],
    breathing: { delay: 200, dt: [700, 150, 600], vs: { chestInhale: [0.9, 0.9, 0] } },
  },
  disgust: { from: "disgust", eyeContact: [0.5, 0.8] },
};

type MoodHost = {
  animMoods: Record<string, { baseline: Record<string, number>; speech: unknown; anims: { name: string }[] }>;
  avatar?: Record<string, unknown>;
  setMood: (m: string) => void;
};

/** Moods read clearly on screen only a bit stronger than "natural" values. */
const INTENSITY = 1.4;
/** Custom head/eye controls are angles, not shape weights: they are not scaled. */
const ANGLES = new Set(["headRotateX", "headRotateY", "headRotateZ", "eyesLookDown", "eyesLookUp"]);

type Anim = { name: string; vs?: Record<string, unknown[]> } & Record<string, unknown>;

/**
 * TalkingHead's small "life" animations (mouth, misc) vary some face parts between fixed values starting at 0,
 * which overwrites the mood's resting face for exactly those parts. Rebase them on the mood: small variations
 * around its own value.
 */
function rebase(anim: Anim, baseline: Record<string, number>): Anim {
  if (!anim.vs || (anim.name !== "mouth" && anim.name !== "misc")) return anim;
  const vs: Record<string, unknown[]> = {};
  for (const [mt, values] of Object.entries(anim.vs)) {
    const b = baseline[mt] ?? 0;
    vs[mt] = values.map((v) =>
      Array.isArray(v) && typeof v[0] === "number" && typeof v[1] === "number"
        ? [Math.min(1, b + (v[0] as number) * 0.5), Math.min(1, b + (v[1] as number) * 0.5), ...v.slice(2)]
        : v,
    );
  }
  return { ...anim, vs };
}

/** Add the moods to a TalkingHead instance (after showAvatar). */
export function registerMoods(h: MoodHost) {
  const original = Object.fromEntries(
    Object.entries(h.animMoods).map(([k, v]) => [k, { ...v, baseline: { ...v.baseline }, anims: [...v.anims] }]),
  );
  for (const [name, face] of Object.entries(MOOD_FACES)) {
    const base = original[face.from] ?? original.neutral;
    const baseline: Record<string, number> = { ...base.baseline };
    for (const [mt, v] of Object.entries(face.baseline ?? {})) baseline[mt] = ANGLES.has(mt) ? v : Math.min(1, v * INTENSITY);
    const anims = (base.anims as Anim[]).map((a) =>
      a.name === "breathing" && face.breathing ? { name: "breathing", ...face.breathing } : rebase(a, baseline),
    );
    h.animMoods[name] = { baseline, speech: base.speech, anims };
  }
}

/** Change mood, including how much the patient looks at the doctor. */
export function applyMood(h: MoodHost, mood: Mood) {
  const face = MOOD_FACES[mood] ?? MOOD_FACES.neutral;
  if (h.avatar) {
    h.avatar.avatarIdleEyeContact = face.eyeContact[0];
    h.avatar.avatarSpeakingEyeContact = face.eyeContact[1];
  }
  h.setMood(MOOD_FACES[mood] ? mood : "neutral");
}

/** What the body-language model chose for the patient's current answer. */
export type Expression = {
  mood: Mood;
  gesture: "none" | "shrug" | "handup" | "index" | "thumbup" | "thumbdown" | "side";
  face:
    | "none"
    | "nod"
    | "head_shake"
    | "smile"
    | "laugh"
    | "frown"
    | "roll_eyes"
    | "thinking"
    | "grimace"
    | "shocked"
    | "sad";
  /** Changes on every call, so the same expression can play twice. */
  at: number;
};

/** Facial reactions -> TalkingHead emoji animations. */
export const FACE_EMOJI: Record<Exclude<Expression["face"], "none">, string> = {
  nod: "yes",
  head_shake: "no",
  smile: "😊",
  laugh: "😂",
  frown: "😠",
  roll_eyes: "🙄",
  thinking: "🤔",
  grimace: "😬",
  shocked: "😱",
  sad: "😞",
};

/** Mouth shapes driven from the patient's voice. */
export const VISEMES = ["aa", "E", "I", "O", "U", "SS", "PP"] as const;
type Viseme = (typeof VISEMES)[number];

/**
 * Lip sync from the live voice: the WebRTC audio stream goes through an analyser (it is not played twice),
 * and loudness plus a rough vowel colour from the spectrum give the mouth shapes for each frame.
 */
export class StreamLipsync {
  private ctx: AudioContext;
  private analyser: AnalyserNode;
  private data: Uint8Array<ArrayBuffer>;
  private peak = 0.2;
  private lastVoice = 0;
  private smooth: Record<Viseme, number> = { aa: 0, E: 0, I: 0, O: 0, U: 0, SS: 0, PP: 0 };

  constructor(stream: MediaStream) {
    this.ctx = new AudioContext();
    const source = this.ctx.createMediaStreamSource(stream);
    this.analyser = this.ctx.createAnalyser();
    this.analyser.fftSize = 1024;
    this.analyser.smoothingTimeConstant = 0.25;
    source.connect(this.analyser);
    this.data = new Uint8Array(new ArrayBuffer(this.analyser.frequencyBinCount));
    void this.ctx.resume();
  }

  private band(fromHz: number, toHz: number): number {
    const hz = this.ctx.sampleRate / this.analyser.fftSize;
    const a = Math.max(1, Math.floor(fromHz / hz));
    const b = Math.min(this.data.length - 1, Math.ceil(toHz / hz));
    let sum = 0;
    for (let i = a; i <= b; i++) sum += this.data[i];
    return sum / ((b - a + 1) * 255);
  }

  /** Mouth shapes for this frame; speaking stays true for a short moment after the voice stops. */
  sample(now: number): { speaking: boolean; visemes: Record<Viseme, number> } {
    this.analyser.getByteFrequencyData(this.data);
    const low = this.band(150, 700);
    const mid = this.band(700, 1900);
    const high = this.band(2500, 6500);
    const level = Math.max(low, mid);
    this.peak = Math.max(this.peak * 0.997, level, 0.12);
    const voiced = level > 0.07;
    if (voiced) this.lastVoice = now;
    const speaking = now - this.lastVoice < 280;

    const open = voiced ? Math.min(1, Math.max(0, (level / this.peak - 0.15) / 0.65)) : 0;
    const colour = mid / Math.max(low + mid, 1e-3); // high: E/I, low: O/U
    const clamp = (x: number) => Math.min(1, Math.max(0, x));
    const o = open * clamp((0.42 - colour) / 0.2);
    const e = open * clamp((colour - 0.52) / 0.2);
    const target: Record<Viseme, number> = {
      aa: Math.max(0, open - o - e) * 0.9,
      O: o * 0.75,
      U: o * 0.35,
      E: e * 0.7,
      I: e * 0.35,
      SS: voiced && high > mid * 0.9 && open < 0.4 ? 0.5 : 0,
      // Short closures between syllables look like real speech.
      PP: speaking && !voiced ? 0.35 : 0,
    };
    for (const k of VISEMES) this.smooth[k] += (target[k] - this.smooth[k]) * 0.55;
    return { speaking, visemes: { ...this.smooth } };
  }

  close() {
    void this.ctx.close();
  }
}
