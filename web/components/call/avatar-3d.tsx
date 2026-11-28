"use client";

import { useEffect, useRef, useState } from "react";
import type { TalkingHead } from "@met4citizen/talkinghead";
import { applyMood, AVATARS, FACE_EMOJI, registerMoods, StreamLipsync, VISEMES, type Expression } from "@/lib/avatar";
import { cn } from "@/lib/utils";

/**
 * The patient as a talking 3D person: the mouth follows the live voice, mood, gestures and facial
 * reactions come from the voice model (express tool), and blinking, breathing and eye contact run on their own.
 */
export function Avatar3D({
  avatar,
  name,
  stream,
  expression,
  speaking,
  className,
  onError,
}: {
  avatar: string;
  name: string;
  /** The patient's voice (WebRTC); null until connected. */
  stream: MediaStream | null;
  expression: Expression | null;
  speaking: boolean;
  className?: string;
  /** The model could not be shown (e.g. no WebGL): show the portrait instead. */
  onError?: () => void;
}) {
  const node = useRef<HTMLDivElement>(null);
  const head = useRef<TalkingHead | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const config = AVATARS[avatar];

  // Load the model once.
  useEffect(() => {
    if (!config || !node.current) return;
    let disposed = false;
    const el = node.current;
    (async () => {
      const [{ TalkingHead }, THREE] = await Promise.all([import("@met4citizen/talkinghead"), import("three")]);
      if (disposed) return;
      const h = new TalkingHead(el, {
        lipsyncModules: [],
        lipsyncLang: "en",
        // Head and upper body, close like a video call; hands still visible for gestures.
        cameraView: "upper",
        cameraDistance: -0.9,
        cameraY: -0.25,
        cameraRotateEnable: false,
        cameraPanEnable: false,
        cameraZoomEnable: false,
        modelFPS: 30,
        avatarMood: "neutral",
        avatarIdleEyeContact: 0.6,
        avatarSpeakingEyeContact: 0.85,
        // Softer, warmer light than the default (which washes out the skin).
        lightAmbientIntensity: 1.1,
        lightDirectColor: 0xc8b8a8,
        lightDirectIntensity: 18,
      });
      await h.showAvatar({ url: config.url, body: config.body, avatarMood: "neutral", lipsyncLang: "en",
        retarget: config.retarget, baseline: config.baseline });
      // The patient's look: recoloured textures replace the model's own.
      if (config.textures && h.armature) {
        const loader = new THREE.TextureLoader();
        const jobs: Promise<void>[] = [];
        h.armature.traverse((obj) => {
          const mesh = obj as import("three").Mesh;
          const material = mesh.isMesh ? (mesh.material as import("three").MeshStandardMaterial) : null;
          const url = material ? config.textures?.[material.name] : undefined;
          if (!material || !url) return;
          jobs.push(
            loader.loadAsync(url).then((tex) => {
              tex.flipY = false;
              tex.colorSpace = THREE.SRGBColorSpace;
              material.map = tex;
              material.needsUpdate = true;
            }),
          );
        });
        await Promise.all(jobs);
      }
      if (disposed) {
        h.dispose();
        return;
      }
      registerMoods(h);
      applyMood(h, "neutral");
      head.current = h;
      // For the browser checks (scripts): the instance behind this element.
      (el as HTMLDivElement & { talkingHead?: TalkingHead }).talkingHead = h;
      setState("ready");
    })().catch((err) => {
      console.error("Avatar failed to load", err);
      if (!disposed) {
        setState("error");
        onError?.();
      }
    });
    return () => {
      disposed = true;
      head.current?.stop();
      head.current?.dispose();
      head.current = null;
    };
    // Load once per avatar; onError is a callback that may change identity.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [avatar]);

  // Lip sync from the live voice, plus hand movement while talking.
  useEffect(() => {
    if (state !== "ready" || !stream || stream.getAudioTracks().length === 0) return;
    const lips = new StreamLipsync(stream);
    let frame = 0;
    let talking = false;
    let nextHands = 0;
    const tick = (now: number) => {
      const h = head.current;
      if (h) {
        const { speaking: voiced, visemes } = lips.sample(now);
        for (const v of VISEMES) {
          const mt = h.mtAvatar[`viseme_${v}`];
          if (!mt) continue;
          mt.realtime = voiced ? visemes[v] : null;
          mt.needsUpdate = true;
        }
        if (voiced !== talking) {
          talking = voiced;
          h.isSpeaking = voiced; // eye contact and livelier head while talking
          if (voiced) nextHands = now;
        }
        if (talking && now >= nextHands) {
          const hands = config.hands ?? { chance: 0.5, everyMs: [2500, 5000] };
          h.speakWithHands(0, hands.chance);
          nextHands = now + hands.everyMs[0] + Math.random() * (hands.everyMs[1] - hands.everyMs[0]);
        }
      }
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(frame);
      lips.close();
      const h = head.current;
      if (h) {
        for (const v of VISEMES) {
          const mt = h.mtAvatar[`viseme_${v}`];
          if (mt) {
            mt.realtime = null;
            mt.needsUpdate = true;
          }
        }
        h.isSpeaking = false;
      }
    };
    // config follows avatar, which the load effect already tracks.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state, stream]);

  // Mood, gesture and facial reaction from the voice model.
  useEffect(() => {
    const h = head.current;
    if (!h || !expression) return;
    applyMood(h, expression.mood);
    if (expression.gesture !== "none") h.playGesture(expression.gesture, 2.5, Math.random() < 0.5);
    if (expression.face !== "none") {
      let anim = h.animEmojis[FACE_EMOJI[expression.face]];
      if (anim?.link) anim = h.animEmojis[anim.link];
      if (anim) {
        h.lookAtCamera(500);
        h.animQueue.push(h.animFactory(anim));
      }
    }
  }, [expression, state]);

  if (!config) return null;
  return (
    <div
      className={cn(
        "relative overflow-hidden rounded-2xl bg-gradient-to-b from-slate-600 via-slate-700 to-slate-900 ring-2 transition-all",
        speaking ? "ring-emerald-400" : "ring-transparent",
        className,
      )}
      data-state={state}
      data-mood={expression?.mood ?? "neutral"}
      data-gesture={expression?.gesture ?? "none"}
      data-face={expression?.face ?? "none"}
    >
      <div ref={node} className="absolute inset-0" aria-label={`${name}, 3D avatar`} role="img" />
      {state === "loading" && (
        <p className="absolute inset-0 grid place-items-center text-sm text-white/70">Loading {name}…</p>
      )}
      <span className="absolute bottom-3 left-3 rounded-md bg-black/50 px-2 py-1 text-sm text-white">{name}</span>
    </div>
  );
}
