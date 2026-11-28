"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api, type CaseFull, type PatientPersona } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { errorText } from "@/components/auth/auth-form";

type Options<K extends keyof PatientPersona> = { value: PatientPersona[K]; label: string }[];

const LITERACY: Options<"health_literacy"> = [
  { value: "low", label: "Low: everyday words, asks what terms mean" },
  { value: "medium", label: "Medium: some everyday medical words" },
  { value: "high", label: "High: follows medical explanations" },
];
const TALK: Options<"talkativeness"> = [
  { value: "brief", label: "Brief: short answers, needs follow-up questions" },
  { value: "normal", label: "Normal" },
  { value: "talkative", label: "Talkative: side stories, needs steering" },
];
const FILLERS: Options<"filler_words"> = [
  { value: "few", label: "Few" },
  { value: "some", label: "Some (um, well)" },
  { value: "many", label: "Many, restarts sentences" },
];
const GRAMMAR: Options<"grammar_mistakes"> = [
  { value: "auto", label: "From the language level" },
  { value: "none", label: "Correct grammar" },
  { value: "some", label: "Some mistakes" },
  { value: "many", label: "Many mistakes" },
];
const STRENGTH: Options<"accent_strength"> = [
  { value: "light", label: "Light" },
  { value: "strong", label: "Strong, mispronounces some words" },
];

const input = "mt-1 w-full rounded-lg border bg-background px-2 py-1.5 text-sm";

/** Admin: who the patient is and how they sound. Feeds the patient prompt. */
export function PersonaForm({ c, onSaved }: { c: CaseFull; onSaved: (c: CaseFull) => void }) {
  const [p, setP] = useState<PatientPersona>(c.patient);
  const set = <K extends keyof PatientPersona>(key: K, value: PatientPersona[K]) => setP((prev) => ({ ...prev, [key]: value }));
  const text = (key: "occupation" | "background" | "speaks_for" | "accent" | "mood_shift", value: string) =>
    set(key, value.trim() ? value : null);
  const save = useMutation({ mutationFn: () => api.setCasePersona(c.id, p), onSuccess: onSaved });
  const changed = JSON.stringify(p) !== JSON.stringify(c.patient);

  const select = <K extends "health_literacy" | "talkativeness" | "filler_words" | "grammar_mistakes" | "accent_strength">(
    key: K,
    label: string,
    options: Options<K>,
  ) => (
    <label className="text-sm">
      <span className="font-medium">{label}</span>
      <select value={p[key] as string} onChange={(e) => set(key, e.target.value as PatientPersona[K])} className={input}>
        {options.map((o) => (
          <option key={o.value as string} value={o.value as string}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  );

  return (
    <section>
      <h2 className="text-lg font-semibold">Personality and voice</h2>
      <p className="mt-1 text-sm text-muted-foreground">
        Who the patient is and how they talk. Used for the next calls; the patient prompt preview below shows the result.
      </p>
      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <label className="text-sm">
          <span className="font-medium">How they feel</span>
          <textarea
            value={p.emotional_state}
            onChange={(e) => set("emotional_state", e.target.value)}
            maxLength={300}
            className={`${input} min-h-16`}
          />
        </label>
        <label className="text-sm">
          <span className="font-medium">How their mood changes</span>
          <textarea
            value={p.mood_shift ?? ""}
            onChange={(e) => text("mood_shift", e.target.value)}
            maxLength={300}
            placeholder="e.g. Gets angry when rushed, calms down when listened to"
            className={`${input} min-h-16`}
          />
        </label>
        <label className="text-sm sm:col-span-2">
          <span className="font-medium">How they talk</span>
          <textarea
            value={p.speech_style}
            onChange={(e) => set("speech_style", e.target.value)}
            maxLength={300}
            className={`${input} min-h-14`}
          />
        </label>
        {select("talkativeness", "How much they say", TALK)}
        {select("filler_words", "Filler words", FILLERS)}
        {select("grammar_mistakes", "Grammar", GRAMMAR)}
        {select("health_literacy", "Health knowledge", LITERACY)}
        <label className="text-sm">
          <span className="font-medium">Accent</span>
          <input
            value={p.accent ?? ""}
            onChange={(e) => text("accent", e.target.value)}
            maxLength={60}
            placeholder="None, or e.g. Turkish, Scottish"
            className={input}
          />
        </label>
        {p.accent ? select("accent_strength", "Accent strength", STRENGTH) : <span />}
        <label className="text-sm">
          <span className="font-medium">Job</span>
          <input value={p.occupation ?? ""} onChange={(e) => text("occupation", e.target.value)} maxLength={100} className={input} />
        </label>
        <label className="text-sm">
          <span className="font-medium">Speaks for (relative)</span>
          <input
            value={p.speaks_for ?? ""}
            onChange={(e) => text("speaks_for", e.target.value)}
            maxLength={200}
            placeholder="e.g. her son Emir (3 years); empty = the patient"
            className={input}
          />
        </label>
        <label className="text-sm sm:col-span-2">
          <span className="font-medium">Life situation</span>
          <textarea
            value={p.background ?? ""}
            onChange={(e) => text("background", e.target.value)}
            maxLength={600}
            className={`${input} min-h-16`}
          />
        </label>
      </div>
      <div className="mt-4 flex items-center gap-3">
        <Button onClick={() => save.mutate()} disabled={!changed || save.isPending}>
          {save.isPending ? "Saving…" : "Save personality"}
        </Button>
        {save.isSuccess && !changed && <span className="text-sm text-success">Saved.</span>}
      </div>
      {save.error && <p className="mt-2 text-sm text-destructive">{errorText(save.error)}</p>}
    </section>
  );
}
