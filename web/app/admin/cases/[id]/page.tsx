"use client";

import { use, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AVATARS } from "@/lib/avatar";
import { AvatarPreview } from "@/components/admin/avatar-preview";
import { api, ApiError, type CaseFull, type ConsultationLanguage, type SimulationSettings, type Strictness, type Voice } from "@/lib/api";
import { patientLine, spokenLanguages } from "@/lib/cases";
import { Button } from "@/components/ui/button";
import { errorText } from "@/components/auth/auth-form";
import { CaseMediaManager } from "@/components/admin/case-media";
import { PersonaForm } from "@/components/admin/persona-form";
import { CaseEditor } from "@/components/admin/case-editor";

const VOICES: Voice[] = ["alloy", "ash", "ballad", "cedar", "coral", "echo", "marin", "sage", "shimmer", "verse"];
const STRICTNESS: Record<Strictness, string> = {
  lenient: "Open: tells a topic's facts on general questions",
  normal: "Normal: tells what a question targets",
  strict: "Reserved: only on specific questions, short answers",
};

/** Admin: one case with everything students never see, and its simulation settings. */
export default function AdminCasePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const found = useQuery({ queryKey: ["admin-case", id], queryFn: () => api.adminCase(id) });
  if (found.error) return <p className="text-sm text-destructive">{errorText(found.error)}</p>;
  if (!found.data) return <p className="text-sm text-muted-foreground">Loading…</p>;
  return <CaseAdmin key={found.data.id} c={found.data} />;
}

function CaseAdmin({ c }: { c: CaseFull }) {
  const queryClient = useQueryClient();
  const onSaved = (updated: CaseFull) => {
    queryClient.setQueryData(["admin-case", c.id], updated);
    void queryClient.invalidateQueries({ queryKey: ["admin-cases"] });
  };
  const status = useMutation({
    mutationFn: () => api.setCaseStatus(c.id, c.status === "published" ? "draft" : "published"),
    onSuccess: onSaved,
  });

  return (
    <div className="space-y-10">
      <div>
        <Link href="/admin/cases" className="text-sm text-muted-foreground hover:text-foreground">
          All patients
        </Link>
        <h1 className="mt-2 text-2xl font-bold tracking-tight">{c.title}</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {patientLine(c)} · {c.specialty.name_en} · speaks {spokenLanguages(c)} · {c.source === "seed" ? "seed case" : c.source}
        </p>
        <div className="mt-3 flex items-center gap-3">
          <span className="text-sm">{c.status === "published" ? "Published: students see this patient." : "Draft: students do not see this patient."}</span>
          <Button size="sm" variant="outline" onClick={() => status.mutate()} disabled={status.isPending}>
            {c.status === "published" ? "Set to draft" : "Publish"}
          </Button>
        </div>
        {status.error && <p className="mt-1 text-sm text-destructive">{errorText(status.error)}</p>}
      </div>

      <SourceInfo id={c.id} />
      <CaseEditor c={c} onSaved={onSaved} />
      <PersonaForm c={c} onSaved={onSaved} />
      <SimulationForm c={c} onSaved={onSaved} />
      <CaseMediaManager c={c} />
      <PromptPreview id={c.id} language={c.language} />
      <JsonEditor c={c} onSaved={onSaved} />
    </div>
  );
}

/** Where the case comes from; drafts from the web list their sources. */
function SourceInfo({ id }: { id: string }) {
  const meta = useQuery({ queryKey: ["admin-case-meta", id], queryFn: () => api.adminCaseMeta(id) });
  if (!meta.data) return null;
  const m = meta.data;
  return (
    <section className="rounded-lg border p-3 text-sm">
      <p>
        Source: {m.source === "seed" ? "seed file" : m.source === "web" ? "web search" : "added in the app"} ·{" "}
        {m.verified ? "checked" : "not checked yet: read facts and solution before publishing"}
      </p>
      {m.source_urls.length > 0 && (
        <ul className="mt-2 list-disc pl-5">
          {m.source_urls.map((u) => (
            <li key={u}>
              <a href={u} target="_blank" rel="noreferrer noopener" className="underline">
                {u}
              </a>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/** Edit everything at once as JSON (same format as the seed files); checked by the API. */
function JsonEditor({ c, onSaved }: { c: CaseFull; onSaved: (c: CaseFull) => void }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [parseError, setParseError] = useState<string | null>(null);
  const seed = useQuery({ queryKey: ["admin-case-seed", c.id], queryFn: () => api.adminCaseSeed(c.id), enabled: open });
  const save = useMutation({
    mutationFn: (value: unknown) => api.putCaseSeed(c.id, value),
    onSuccess: (updated) => {
      onSaved(updated);
      void queryClient.invalidateQueries({ queryKey: ["admin-case-seed", c.id] });
    },
  });
  const remove = useMutation({
    mutationFn: () => api.deleteCase(c.id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["admin-cases"] });
      router.replace("/admin/cases");
    },
  });
  const current = text || (seed.data ? JSON.stringify(seed.data, null, 2) : "");

  return (
    <section>
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-lg font-semibold">Advanced</h2>
        <Button size="sm" variant="outline" onClick={() => setOpen((v) => !v)}>
          {open ? "Close" : "Edit everything as JSON"}
        </Button>
        <Button
          size="sm"
          variant="destructive"
          disabled={remove.isPending}
          onClick={() => window.confirm(`Delete "${c.title}"? Past conversations keep their feedback.`) && remove.mutate()}
        >
          Delete patient
        </Button>
      </div>
      {remove.error && <p className="mt-1 text-sm text-destructive">{errorText(remove.error)}</p>}
      {open && (
        <div className="mt-3 space-y-2">
          <textarea
            value={current}
            onChange={(e) => setText(e.target.value)}
            spellCheck={false}
            className="min-h-96 w-full rounded-lg border bg-muted/30 p-3 font-mono text-xs"
          />
          <div className="flex items-center gap-3">
            <Button
              size="sm"
              disabled={save.isPending || !current}
              onClick={() => {
                try {
                  setParseError(null);
                  save.mutate(JSON.parse(current));
                } catch {
                  setParseError("This is not valid JSON.");
                }
              }}
            >
              {save.isPending ? "Saving…" : "Save"}
            </Button>
            {save.isSuccess && <span className="text-sm">Saved.</span>}
            {(parseError || save.error) && (
              <span className="text-sm text-destructive">
                {parseError ??
                  (save.error instanceof ApiError && save.error.issues.length
                    ? save.error.issues.map((i) => `${i.loc.slice(1).join(".")}: ${i.msg}`).join("; ")
                    : errorText(save.error))}
              </span>
            )}
          </div>
        </div>
      )}
    </section>
  );
}

function SimulationForm({ c, onSaved }: { c: CaseFull; onSaved: (c: CaseFull) => void }) {
  const [s, setS] = useState<SimulationSettings>(c.simulation);
  const save = useMutation({
    mutationFn: () =>
      api.setCaseSimulation(c.id, {
        ...s,
        opening_line: s.opening_line?.trim() || null,
        extra_prompt: s.extra_prompt?.trim() || null,
      }),
    onSuccess: onSaved,
  });
  const field = "mt-1 w-full rounded-md border bg-background px-2 py-1.5 text-sm";

  return (
    <section>
      <h2 className="text-lg font-semibold">Simulation</h2>
      <form
        className="mt-3 grid gap-4 sm:grid-cols-2"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <label className="text-sm font-medium">
          Voice
          <select className={field} value={s.voice} onChange={(e) => setS({ ...s, voice: e.target.value as Voice })}>
            {VOICES.map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        </label>
        <label className="text-sm font-medium">
          Speed ({s.speed.toFixed(2)})
          <input
            type="range"
            min={0.7}
            max={1.3}
            step={0.05}
            value={s.speed}
            onChange={(e) => setS({ ...s, speed: Number(e.target.value) })}
            className="mt-2 w-full"
          />
        </label>
        <label className="text-sm font-medium">
          How much the patient tells
          <select
            className={field}
            value={s.disclosure_strictness}
            onChange={(e) => setS({ ...s, disclosure_strictness: e.target.value as Strictness })}
          >
            {(Object.keys(STRICTNESS) as Strictness[]).map((k) => (
              <option key={k} value={k}>
                {STRICTNESS[k]}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm font-medium">
          Time limit (minutes)
          <input
            type="number"
            min={3}
            max={30}
            className={field}
            value={s.time_limit_minutes}
            onChange={(e) => setS({ ...s, time_limit_minutes: Number(e.target.value) })}
          />
        </label>
        <label className="text-sm font-medium sm:col-span-2">
          Opening line (the patient speaks first)
          <input
            className={field}
            maxLength={300}
            value={s.opening_line ?? ""}
            onChange={(e) => setS({ ...s, opening_line: e.target.value })}
          />
        </label>
        <label className="text-sm font-medium sm:col-span-2">
          Shown in the call as
          <select
            className={field}
            value={s.avatar ?? ""}
            onChange={(e) => setS({ ...s, avatar: e.target.value || null })}
          >
            <option value="">Portrait</option>
            {Object.keys(AVATARS).map((a) => (
              <option key={a} value={a}>
                3D avatar ({a}): face, mouth and hands move
              </option>
            ))}
          </select>
        </label>
        {s.avatar && AVATARS[s.avatar] && (
          <div className="sm:col-span-2">
            <AvatarPreview avatar={s.avatar} name={c.patient_name} />
          </div>
        )}
        <label className="text-sm font-medium sm:col-span-2">
          Extra instructions for the patient
          <textarea
            className={`${field} min-h-24`}
            maxLength={2000}
            value={s.extra_prompt ?? ""}
            onChange={(e) => setS({ ...s, extra_prompt: e.target.value })}
          />
        </label>
        <div className="flex items-center gap-3 sm:col-span-2">
          <Button type="submit" disabled={save.isPending}>
            {save.isPending ? "Saving…" : "Save simulation"}
          </Button>
          {save.isSuccess && <span className="text-sm">Saved. Applies to the next call.</span>}
          {save.error && <span className="text-sm text-destructive">{errorText(save.error)}</span>}
        </div>
      </form>
    </section>
  );
}

function PromptPreview({ id, language }: { id: string; language: ConsultationLanguage }) {
  const [lang, setLang] = useState<ConsultationLanguage>(language);
  const [open, setOpen] = useState(false);
  const prompt = useQuery({ queryKey: ["admin-case-prompt", id, lang], queryFn: () => api.adminCasePrompt(id, lang), enabled: open });
  return (
    <section>
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-lg font-semibold">Patient prompt</h2>
        <select value={lang} onChange={(e) => setLang(e.target.value as ConsultationLanguage)} className="h-7 rounded-md border bg-background px-2 text-sm">
          <option value="de">German call</option>
          <option value="en">English call</option>
        </select>
        <Button size="sm" variant="outline" onClick={() => setOpen((v) => !v)}>
          {open ? "Hide" : "Show"}
        </Button>
      </div>
      <p className="mt-1 text-sm text-muted-foreground">What the voice model gets. It never contains the solution.</p>
      {open && (
        <pre className="mt-3 max-h-96 overflow-auto whitespace-pre-wrap rounded-lg border bg-muted/30 p-3 text-xs">
          {prompt.data?.prompt ?? (prompt.error ? errorText(prompt.error) : "Loading…")}
        </pre>
      )}
    </section>
  );
}
