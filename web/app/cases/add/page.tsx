"use client";

import { useCallback, useState } from "react";
import Link from "next/link";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api, type CaseDraft, type ConsultationLanguage } from "@/lib/api";
import { can } from "@/lib/permissions";
import { useDictation } from "@/lib/useDictation";
import { Button } from "@/components/ui/button";
import { errorText } from "@/components/auth/auth-form";
import { cn } from "@/lib/utils";

type Mode = "text" | "file" | "web";
const MODES: { key: Mode; label: string; hint: string }[] = [
  { key: "text", label: "Text or voice", hint: "Describe the patient in your own words: who they are, the story, what makes the conversation hard." },
  { key: "file", label: "File", hint: "A case description as PDF, Word, PowerPoint or text (up to 10 MB)." },
  { key: "web", label: "Web search", hint: "Searches published teaching cases and case reports. The result is unverified until an admin checks it." },
];

/** Add a patient: the model builds a draft case; an admin checks it before students see it. */
export default function AddPatientPage() {
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: 60_000 });
  const specialties = useQuery({ queryKey: ["case-specialties"], queryFn: api.caseSpecialties });
  const tasks = useQuery({ queryKey: ["case-tasks"], queryFn: api.caseTasks });
  const [mode, setMode] = useState<Mode>("text");
  const [language, setLanguage] = useState<ConsultationLanguage>("en");
  const [specialty, setSpecialty] = useState("");
  const [task, setTask] = useState("");
  const [text, setText] = useState("");
  const [topic, setTopic] = useState("");
  const [file, setFile] = useState<File | null>(null);

  const appendSpoken = useCallback((t: string) => setText((prev) => (prev.trim() ? `${prev.trimEnd()} ${t}` : t)), []);
  const dictation = useDictation({ onFinal: appendSpoken });
  const listening = dictation.status === "connecting" || dictation.status === "listening" || dictation.status === "finishing";

  const add = useMutation({
    mutationFn: (): Promise<CaseDraft> => {
      const fields = { language, specialty: specialty || undefined, task: task || undefined };
      if (mode === "file" && file) return api.caseDraftFromFile(file, fields);
      if (mode === "web") return api.caseDraftFromWeb({ topic: topic.trim(), ...fields });
      return api.caseDraftFromText({ text: text.trim(), ...fields });
    },
  });
  const ready = mode === "text" ? text.trim().length >= 40 : mode === "file" ? Boolean(file) : topic.trim().length >= 3;
  const select = "h-8 rounded-md border bg-background px-2 text-sm";

  if (add.data) {
    return (
      <div className="mx-auto max-w-2xl px-6 py-10">
        <h1 className="text-2xl font-bold tracking-tight">Draft saved</h1>
        <p className="mt-2">
          &ldquo;{add.data.title}&rdquo; is a draft. Students see it once an admin has checked and published it.
        </p>
        {add.data.source_urls.length > 0 && (
          <ul className="mt-3 list-disc pl-5 text-sm">
            {add.data.source_urls.map((u) => (
              <li key={u}>
                <a href={u} target="_blank" rel="noreferrer noopener" className="underline">
                  {u}
                </a>
              </li>
            ))}
          </ul>
        )}
        <div className="mt-6 flex gap-3">
          {can(me.data, "knowledge.edit") && (
            <Link href={`/admin/cases/${add.data.id}`} className="underline">
              Check and publish it
            </Link>
          )}
          <button type="button" className="underline" onClick={() => add.reset()}>
            Add another
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl px-6 py-10">
      <Link href="/cases" className="text-sm text-muted-foreground hover:text-foreground">
        All patients
      </Link>
      <h1 className="mt-2 text-2xl font-bold tracking-tight">Add a patient</h1>
      <p className="mt-2 text-muted-foreground">
        The patient must be fictional. Real names and details are replaced. An admin checks every new patient.
      </p>

      <div role="tablist" className="mt-6 flex gap-2">
        {MODES.map((m) => (
          <button
            key={m.key}
            role="tab"
            aria-selected={mode === m.key}
            onClick={() => setMode(m.key)}
            className={cn(
              "rounded-full border px-3 py-1 text-sm",
              mode === m.key ? "border-primary bg-primary/10 font-medium text-primary" : "text-muted-foreground hover:bg-muted",
            )}
          >
            {m.label}
          </button>
        ))}
      </div>
      <p className="mt-2 text-sm text-muted-foreground">{MODES.find((m) => m.key === mode)?.hint}</p>

      <div className="mt-4">
        {mode === "text" && (
          <>
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="e.g. 67-year-old farmer, speaks only a little German, comes with shortness of breath for two weeks…"
              className="min-h-40 w-full resize-y rounded border bg-background p-3 text-sm"
            />
            {dictation.interim && <p className="mt-1 text-sm italic text-muted-foreground">{dictation.interim}</p>}
            <div className="mt-2">
              {dictation.status === "listening" ? (
                <Button size="sm" variant="destructive" onClick={dictation.stop}>
                  Stop
                </Button>
              ) : (
                <Button size="sm" variant="outline" onClick={dictation.start} disabled={listening}>
                  Speak
                </Button>
              )}
              {dictation.errorMsg && <span className="ml-2 text-xs text-destructive">{dictation.errorMsg}</span>}
            </div>
          </>
        )}
        {mode === "file" && (
          <input
            type="file"
            accept=".pdf,.docx,.pptx,.txt,.md,.csv"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="text-sm"
          />
        )}
        {mode === "web" && (
          <input
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            maxLength={300}
            placeholder="e.g. community-acquired pneumonia in an older woman, breaking bad news"
            className="h-9 w-full rounded-md border bg-background px-3 text-sm"
          />
        )}
      </div>

      <div className="mt-4 flex flex-wrap gap-3 text-sm">
        <label className="flex items-center gap-2">
          Language
          <select className={select} value={language} onChange={(e) => setLanguage(e.target.value as ConsultationLanguage)}>
            <option value="en">English</option>
            <option value="de">German</option>
          </select>
        </label>
        <label className="flex items-center gap-2">
          Specialty
          <select className={select} value={specialty} onChange={(e) => setSpecialty(e.target.value)}>
            <option value="">Let the model choose</option>
            {specialties.data?.map((s) => (
              <option key={s.key} value={s.key}>
                {s.name_en}
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2">
          Conversation
          <select className={select} value={task} onChange={(e) => setTask(e.target.value)}>
            <option value="">Let the model choose</option>
            {tasks.data?.map((t) => (
              <option key={t.key} value={t.key}>
                {t.name_en}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="mt-6 flex items-center gap-3">
        <Button onClick={() => add.mutate()} disabled={!ready || add.isPending || listening}>
          {add.isPending ? (mode === "web" ? "Searching and writing…" : "Writing the case…") : "Build the patient"}
        </Button>
        {add.isPending && <span className="text-sm text-muted-foreground">This can take up to a minute.</span>}
      </div>
      {add.error && <p className="mt-2 text-sm text-destructive">{errorText(add.error)}</p>}
    </div>
  );
}
