"use client";

import { useState } from "react";
import { Avatar3D } from "@/components/call/avatar-3d";
import { FACE_EMOJI, MOODS, type Expression } from "@/lib/avatar";
import { cn } from "@/lib/utils";

const GESTURES: Expression["gesture"][] = ["shrug", "handup", "index", "thumbup", "thumbdown", "side"];
const FACES = Object.keys(FACE_EMOJI) as Exclude<Expression["face"], "none">[];

const label = (s: string) => s.replace("_", " ");

/** Admin: see how the 3D patient looks in each mood, gesture and facial reaction (as chosen in the call). */
export function AvatarPreview({ avatar, name }: { avatar: string; name: string }) {
  const [expression, setExpression] = useState<Expression>({ mood: "neutral", gesture: "none", face: "none", at: 0 });
  const play = (change: Partial<Expression>) =>
    setExpression((e) => ({ ...e, gesture: "none", face: "none", ...change, at: Date.now() }));
  const chip = (active: boolean) =>
    cn("rounded-full border px-2.5 py-1 text-xs capitalize", active ? "border-primary bg-teal-soft text-primary" : "hover:bg-muted");
  return (
    <div className="grid gap-3 rounded-xl border p-3 lg:grid-cols-[1fr_16rem]">
      <Avatar3D avatar={avatar} name={name} stream={null} expression={expression} speaking={false} className="aspect-video w-full" />
      <div className="space-y-3 text-sm">
        <div>
          <p className="font-medium">Mood</p>
          <div className="mt-1 flex flex-wrap gap-1" role="group" aria-label="Mood">
            {MOODS.map((m) => (
              <button key={m} type="button" className={chip(expression.mood === m)} onClick={() => play({ mood: m })}>
                {m}
              </button>
            ))}
          </div>
        </div>
        <div>
          <p className="font-medium">Gesture</p>
          <div className="mt-1 flex flex-wrap gap-1" role="group" aria-label="Gesture">
            {GESTURES.map((g) => (
              <button key={g} type="button" className={chip(false)} onClick={() => play({ gesture: g })}>
                {label(g)}
              </button>
            ))}
          </div>
        </div>
        <div>
          <p className="font-medium">Reaction</p>
          <div className="mt-1 flex flex-wrap gap-1" role="group" aria-label="Reaction">
            {FACES.map((f) => (
              <button key={f} type="button" className={chip(false)} onClick={() => play({ face: f })}>
                {label(f)}
              </button>
            ))}
          </div>
        </div>
        <p className="text-xs text-muted-foreground">
          In the call, these are chosen for each answer from what the patient says. The mouth follows the voice.
        </p>
      </div>
    </div>
  );
}
