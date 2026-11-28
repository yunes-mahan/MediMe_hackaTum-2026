// TalkingHead ships no types; the call uses a small part of it (see components/call/avatar-3d.tsx).
declare module "@met4citizen/talkinghead" {
  export class TalkingHead {
    constructor(node: HTMLElement, options?: Record<string, unknown>);
    showAvatar(avatar: Record<string, unknown>, onprogress?: ((e: ProgressEvent) => void) | null): Promise<void>;
    setMood(mood: string): void;
    playGesture(name: string, dur?: number, mirror?: boolean, ms?: number): void;
    speakWithHands(delay?: number, prob?: number): void;
    lookAtCamera(ms: number): void;
    animFactory(template: unknown, loop?: boolean | number): unknown;
    start(): void;
    stop(): void;
    dispose(): void;
    isSpeaking: boolean;
    armature: import("three").Object3D | null;
    animQueue: unknown[];
    animEmojis: Record<string, { link?: string } & Record<string, unknown>>;
    mtAvatar: Record<string, { realtime: number | null; needsUpdate: boolean }>;
    animMoods: Record<string, { baseline: Record<string, number>; speech: unknown; anims: { name: string }[] }>;
    avatar?: Record<string, unknown>;
  }
}
