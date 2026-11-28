"use client";

import { useRef, useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, FileText, Pencil, Plus, RefreshCw, Trash2, Upload, X } from "lucide-react";
import {
  api,
  ApiError,
  type CaseFull,
  type CaseMedia,
  type CaseSeed,
  type ChartItem,
  type Disclosure,
  type Proficiency,
} from "@/lib/api";
import { LANGUAGE_NAMES } from "@/lib/cases";
import { KIND } from "@/components/cases/patient-file";
import { folderOf, STANDARD_FOLDERS } from "@/components/cases/file-explorer";
import { Button } from "@/components/ui/button";
import { errorText } from "@/components/auth/auth-form";

const input = "w-full rounded-lg border bg-background px-2 py-1.5 text-sm";
const area = `${input} min-h-20`;
const CHART_KINDS = Object.keys(KIND) as ChartItem["kind"][];
const DISCLOSURE: Record<Disclosure, string> = {
  volunteered: "May tell (brings it up)",
  on_ask: "When asked",
  after_trust: "After trust",
};
const CATEGORIES = ["symptom", "history", "medication", "allergy", "family", "social", "finding", "concern", "expectation"];
const PROFICIENCY: Record<Proficiency, string> = { native: "native", fluent: "fluent", basic: "basic", poor: "very little" };

/** API validation errors as "facts.2.text: too long". */
function saveError(error: unknown): string {
  if (error instanceof ApiError && error.issues.length) {
    return error.issues.map((i) => `${i.loc.slice(1).join(".")}: ${i.msg}`).join("; ");
  }
  return errorText(error);
}

function slug(text: string, taken: string[]): string {
  const base =
    text
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 40) || "item";
  let id = base;
  for (let n = 2; taken.includes(id); n++) id = `${base}-${n}`;
  return id;
}

const lines = (text: string) => text.split("\n").map((l) => l.trim()).filter(Boolean);

/** The whole case in seed form; each section saves its part through the API's checked seed endpoint. */
export function CaseEditor({ c, onSaved }: { c: CaseFull; onSaved: (c: CaseFull) => void }) {
  const queryClient = useQueryClient();
  const seed = useQuery({ queryKey: ["admin-case-seed", c.id], queryFn: () => api.adminCaseSeed(c.id) });
  const save = async (patch: Partial<CaseSeed>) => {
    const updated = await api.putCaseSeed(c.id, { ...seed.data!, ...patch });
    onSaved(updated);
    await queryClient.invalidateQueries({ queryKey: ["admin-case-seed", c.id] });
    void queryClient.invalidateQueries({ queryKey: ["case-media", c.id] });
  };
  if (seed.error) return <p className="text-sm text-destructive">{errorText(seed.error)}</p>;
  if (!seed.data) return <p className="text-sm text-muted-foreground">Loading the editor…</p>;
  const s = seed.data;
  return (
    <div className="space-y-6">
      <BasicsEditor s={s} save={save} />
      <ListEditor
        title="For today's visit"
        help="Documents the student reads before the call: referral, triage, today's results."
        items={s.chart}
        empty={{ kind: "note" as ChartItem["kind"], title: "", content: "" }}
        save={(chart) => save({ chart })}
        summary={(d) => `${folderOf(d)} · ${KIND[d.kind].label}: ${d.title}`}
        render={(d, set) => <DocFields d={d} set={set} />}
      />
      <RecordsEditor c={c} s={s} save={save} />
      <ListEditor
        title="Story and disclosure"
        help="What the patient knows and when they tell it. The patient never reads this out."
        items={s.facts}
        empty={{ category: "symptom", text: "", disclosure: "on_ask" as Disclosure }}
        save={(facts) => save({ facts })}
        summary={(f) => `${DISCLOSURE[f.disclosure]} · ${f.category}: ${f.text}`}
        render={(f, set) => (
          <div className="grid gap-2 sm:grid-cols-[10rem_12rem_1fr]">
            <select value={f.category} onChange={(e) => set({ ...f, category: e.target.value })} className={input} aria-label="Category">
              {CATEGORIES.map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
            <select
              value={f.disclosure}
              onChange={(e) => set({ ...f, disclosure: e.target.value as Disclosure })}
              className={input}
              aria-label="When the patient tells it"
            >
              {(Object.keys(DISCLOSURE) as Disclosure[]).map((k) => (
                <option key={k} value={k}>
                  {DISCLOSURE[k]}
                </option>
              ))}
            </select>
            <textarea value={f.text} onChange={(e) => set({ ...f, text: e.target.value })} maxLength={600} className={area} aria-label="Fact" />
          </div>
        )}
      />
      <SolutionEditor s={s} save={save} />
      <ChecklistEditor c={c} s={s} save={save} />
      <ListEditor
        title="Practice moments"
        help="Single moments the student can practise before the call."
        items={s.scenarios}
        empty={{ id: "", situation: "", patient_says: "", good_points: [], pitfalls: [] }}
        save={(scenarios) =>
          save({
            scenarios: scenarios.map((sc, i, all) =>
              sc.id ? sc : { ...sc, id: slug(sc.patient_says, all.filter((_, j) => j !== i).map((x) => x.id)) },
            ),
          })
        }
        summary={(sc) => `"${sc.patient_says}"`}
        render={(sc, set) => (
          <div className="grid gap-2">
            <Labeled label="Situation">
              <input value={sc.situation} onChange={(e) => set({ ...sc, situation: e.target.value })} maxLength={400} className={input} />
            </Labeled>
            <Labeled label="The patient says">
              <textarea value={sc.patient_says} onChange={(e) => set({ ...sc, patient_says: e.target.value })} maxLength={600} className={area} />
            </Labeled>
            <LinesField label="Good points (one per line)" value={sc.good_points} onChange={(v) => set({ ...sc, good_points: v })} />
            <LinesField label="Pitfalls (one per line)" value={sc.pitfalls} onChange={(v) => set({ ...sc, pitfalls: v })} />
          </div>
        )}
      />
    </div>
  );
}

function Labeled({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block text-sm">
      <span className="font-medium">{label}</span>
      <div className="mt-1">{children}</div>
    </label>
  );
}

function LinesField({ label, value, onChange }: { label: string; value: string[]; onChange: (v: string[]) => void }) {
  const [text, setText] = useState(value.join("\n"));
  return (
    <Labeled label={label}>
      <textarea
        value={text}
        onChange={(e) => {
          setText(e.target.value);
          onChange(lines(e.target.value));
        }}
        className={area}
      />
    </Labeled>
  );
}

function DocFields<T extends { kind: ChartItem["kind"]; title: string; content: string; folder?: string | null }>({
  d,
  set,
}: {
  d: T;
  set: (d: T) => void;
}) {
  return (
    <div className="grid gap-2 sm:grid-cols-[10rem_1fr]">
      <select value={d.kind} onChange={(e) => set({ ...d, kind: e.target.value as ChartItem["kind"] })} className={input} aria-label="Kind">
        {CHART_KINDS.map((k) => (
          <option key={k} value={k}>
            {KIND[k].label}
          </option>
        ))}
      </select>
      <input value={d.title} onChange={(e) => set({ ...d, title: e.target.value })} maxLength={150} placeholder="Title" className={input} />
      <span className="self-center text-xs text-muted-foreground">Folder</span>
      <input
        value={d.folder ?? ""}
        onChange={(e) => set({ ...d, folder: e.target.value.trim() ? e.target.value : null })}
        maxLength={60}
        list="patient-file-folders"
        placeholder={`Standard: ${folderOf(d)}`}
        className={input}
        aria-label="Folder in the patient file"
      />
      <datalist id="patient-file-folders">
        {STANDARD_FOLDERS.map((f) => (
          <option key={f} value={f} />
        ))}
      </datalist>
      <textarea
        value={d.content}
        onChange={(e) => set({ ...d, content: e.target.value })}
        maxLength={12000}
        placeholder="Text"
        className={`${area} sm:col-span-2`}
      />
    </div>
  );
}

/** A section with Edit, Save and Cancel; errors from the API are shown in it. */
function Section({
  title,
  help,
  editing,
  onEdit,
  onCancel,
  onSave,
  pending,
  error,
  children,
}: {
  title: string;
  help: string;
  editing: boolean;
  onEdit: () => void;
  onCancel: () => void;
  onSave: () => void;
  pending: boolean;
  error: unknown;
  children: ReactNode;
}) {
  return (
    <section className="rounded-2xl border bg-card p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold">{title}</h2>
          <p className="text-sm text-muted-foreground">{help}</p>
        </div>
        {!editing && (
          <Button size="sm" variant="outline" onClick={onEdit}>
            <Pencil aria-hidden className="size-3.5" />
            Edit
          </Button>
        )}
      </div>
      <div className="mt-4">{children}</div>
      {editing && (
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <Button onClick={onSave} disabled={pending}>
            {pending ? "Saving…" : "Save"}
          </Button>
          <Button variant="ghost" onClick={onCancel} disabled={pending}>
            Cancel
          </Button>
          {Boolean(error) && <p className="text-sm text-destructive">{saveError(error)}</p>}
        </div>
      )}
    </section>
  );
}

/** Add, edit, delete and reorder the items of one list of the case. */
function ListEditor<T>({
  title,
  help,
  items,
  empty,
  save,
  summary,
  render,
}: {
  title: string;
  help: string;
  items: T[];
  empty: T;
  save: (items: T[]) => Promise<void>;
  summary: (item: T) => string;
  render: (item: T, set: (item: T) => void, index: number) => ReactNode;
}) {
  const [draft, setDraft] = useState<T[] | null>(null);
  const mutation = useMutation({ mutationFn: (value: T[]) => save(value), onSuccess: () => setDraft(null) });
  const editing = draft !== null;
  const list = draft ?? items;
  const update = (i: number, item: T) => setDraft(list.map((x, j) => (j === i ? item : x)));
  const move = (i: number, by: number) => {
    const next = [...list];
    [next[i], next[i + by]] = [next[i + by], next[i]];
    setDraft(next);
  };
  return (
    <Section
      title={title}
      help={help}
      editing={editing}
      onEdit={() => setDraft(items)}
      onCancel={() => {
        setDraft(null);
        mutation.reset();
      }}
      onSave={() => mutation.mutate(list)}
      pending={mutation.isPending}
      error={mutation.error}
    >
      {list.length === 0 && <p className="text-sm text-muted-foreground">Nothing yet.</p>}
      <ol className="space-y-3">
        {list.map((item, i) => (
          <li key={i} className={editing ? "rounded-xl border p-3" : "text-sm"}>
            {editing ? (
              <>
                {render(item, (v) => update(i, v), i)}
                <div className="mt-2 flex gap-1">
                  <Button size="icon-sm" variant="ghost" aria-label="Move up" disabled={i === 0} onClick={() => move(i, -1)}>
                    <ArrowUp className="size-3.5" />
                  </Button>
                  <Button size="icon-sm" variant="ghost" aria-label="Move down" disabled={i === list.length - 1} onClick={() => move(i, 1)}>
                    <ArrowDown className="size-3.5" />
                  </Button>
                  <Button size="sm" variant="destructive" onClick={() => setDraft(list.filter((_, j) => j !== i))}>
                    <Trash2 aria-hidden className="size-3.5" />
                    Delete
                  </Button>
                </div>
              </>
            ) : (
              <span className="line-clamp-2">{summary(item)}</span>
            )}
          </li>
        ))}
      </ol>
      {editing && (
        <Button size="sm" variant="outline" className="mt-3" onClick={() => setDraft([...list, structuredClone(empty)])}>
          <Plus aria-hidden className="size-3.5" />
          Add
        </Button>
      )}
    </Section>
  );
}

function BasicsEditor({ s, save }: { s: CaseSeed; save: (patch: Partial<CaseSeed>) => Promise<void> }) {
  const specialties = useQuery({ queryKey: ["case-specialties"], queryFn: api.caseSpecialties });
  const tasks = useQuery({ queryKey: ["case-tasks"], queryFn: api.caseTasks });
  const [d, setD] = useState<CaseSeed | null>(null);
  const mutation = useMutation({
    mutationFn: (v: CaseSeed) =>
      save({
        title: v.title.trim(),
        summary: v.summary.trim(),
        hint: v.hint?.trim() || null,
        student_task: v.student_task.trim(),
        difficulty: v.difficulty,
        specialty: v.specialty,
        tasks: v.tasks,
        visit: v.visit,
        languages: v.languages,
      }),
    onSuccess: () => setD(null),
  });
  const v = d ?? s;
  const set = (patch: Partial<CaseSeed>) => setD({ ...v, ...patch });
  const used = v.languages.map((l) => l.code);
  return (
    <Section
      title="Basics and appointment"
      help="Title, what the student sees before the call, specialty, conversation type and languages."
      editing={d !== null}
      onEdit={() => setD(s)}
      onCancel={() => {
        setD(null);
        mutation.reset();
      }}
      onSave={() => mutation.mutate(v)}
      pending={mutation.isPending}
      error={mutation.error}
    >
      <fieldset disabled={d === null} className="grid gap-3 sm:grid-cols-2 disabled:opacity-90">
        <Labeled label="Title">
          <input value={v.title} onChange={(e) => set({ title: e.target.value })} maxLength={150} className={input} />
        </Labeled>
        <Labeled label="Difficulty">
          <select value={v.difficulty} onChange={(e) => set({ difficulty: Number(e.target.value) as 1 | 2 | 3 })} className={input}>
            <option value={1}>Easy</option>
            <option value={2}>Medium</option>
            <option value={3}>Hard</option>
          </select>
        </Labeled>
        <Labeled label="Specialty">
          <select value={v.specialty} onChange={(e) => set({ specialty: e.target.value })} className={input}>
            {(specialties.data ?? []).map((sp) => (
              <option key={sp.key} value={sp.key}>
                {sp.name_en}
              </option>
            ))}
          </select>
        </Labeled>
        <div className="text-sm">
          <span className="font-medium">Conversation types (first is the main one)</span>
          <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1">
            {(tasks.data ?? []).map((t) => (
              <label key={t.key} className="flex items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={v.tasks.includes(t.key)}
                  onChange={(e) => set({ tasks: e.target.checked ? [...v.tasks, t.key] : v.tasks.filter((k) => k !== t.key) })}
                />
                {t.name_en}
              </label>
            ))}
          </div>
        </div>
        <Labeled label="Summary (patient card)">
          <textarea value={v.summary} onChange={(e) => set({ summary: e.target.value })} maxLength={400} className={area} />
        </Labeled>
        <Labeled label="Hint for the student (one line, can be hidden)">
          <textarea value={v.hint ?? ""} onChange={(e) => set({ hint: e.target.value })} maxLength={200} className={area} />
        </Labeled>
        <Labeled label="Task (used for grading and by tutors)">
          <textarea value={v.student_task} onChange={(e) => set({ student_task: e.target.value })} maxLength={800} className={area} />
        </Labeled>
        <div className="grid gap-2">
          <Labeled label="Visit">
            <select
              value={v.visit.type}
              onChange={(e) => set({ visit: { ...v.visit, type: e.target.value as "new" | "returning" } })}
              className={input}
            >
              <option value="new">New patient</option>
              <option value="returning">Returning patient</option>
            </select>
          </Labeled>
          <Labeled label="Booked as">
            <input
              value={v.visit.booked_as}
              onChange={(e) => set({ visit: { ...v.visit, booked_as: e.target.value } })}
              maxLength={100}
              placeholder="e.g. GP referral"
              className={input}
            />
          </Labeled>
          <Labeled label="Reason given at booking">
            <input
              value={v.visit.reason}
              onChange={(e) => set({ visit: { ...v.visit, reason: e.target.value } })}
              maxLength={300}
              placeholder="In the patient's words"
              className={input}
            />
          </Labeled>
        </div>
        <div className="text-sm sm:col-span-2">
          <span className="font-medium">Languages the patient speaks</span>
          <ul className="mt-1 space-y-1.5">
            {v.languages.map((l, i) => (
              <li key={i} className="flex flex-wrap items-center gap-2">
                <select
                  value={l.code}
                  onChange={(e) => set({ languages: v.languages.map((x, j) => (j === i ? { ...x, code: e.target.value } : x)) })}
                  className="rounded-lg border bg-background px-2 py-1.5"
                  aria-label="Language"
                >
                  {Object.entries(LANGUAGE_NAMES).map(([code, name]) => (
                    <option key={code} value={code} disabled={code !== l.code && used.includes(code)}>
                      {name}
                    </option>
                  ))}
                </select>
                <select
                  value={l.proficiency}
                  onChange={(e) =>
                    set({ languages: v.languages.map((x, j) => (j === i ? { ...x, proficiency: e.target.value as Proficiency } : x)) })
                  }
                  className="rounded-lg border bg-background px-2 py-1.5"
                  aria-label="Level"
                >
                  {(Object.keys(PROFICIENCY) as Proficiency[]).map((p) => (
                    <option key={p} value={p}>
                      {PROFICIENCY[p]}
                    </option>
                  ))}
                </select>
                {d !== null && v.languages.length > 1 && (
                  <Button size="icon-sm" variant="ghost" aria-label="Remove language" onClick={() => set({ languages: v.languages.filter((_, j) => j !== i) })}>
                    <X className="size-3.5" />
                  </Button>
                )}
              </li>
            ))}
          </ul>
          {d !== null && (
            <Button
              size="sm"
              variant="outline"
              className="mt-2"
              onClick={() => {
                const code = Object.keys(LANGUAGE_NAMES).find((k) => !used.includes(k));
                if (code) set({ languages: [...v.languages, { code, proficiency: "basic" }] });
              }}
            >
              <Plus aria-hidden className="size-3.5" />
              Add a language
            </Button>
          )}
        </div>
      </fieldset>
    </Section>
  );
}

function SolutionEditor({ s, save }: { s: CaseSeed; save: (patch: Partial<CaseSeed>) => Promise<void> }) {
  const [d, setD] = useState<CaseSeed["solution"] | null>(null);
  const mutation = useMutation({ mutationFn: (solution: CaseSeed["solution"]) => save({ solution }), onSuccess: () => setD(null) });
  const v = d ?? s.solution;
  return (
    <Section
      title="Solution (for grading only)"
      help="Never shown to the voice model. The key facts are what a good student finds out."
      editing={d !== null}
      onEdit={() => setD(s.solution)}
      onCancel={() => {
        setD(null);
        mutation.reset();
      }}
      onSave={() => mutation.mutate(v)}
      pending={mutation.isPending}
      error={mutation.error}
    >
      {d === null ? (
        <dl className="space-y-1 text-sm">
          <dt className="font-medium">Diagnosis</dt>
          <dd>{v.diagnosis}</dd>
          <dt className="font-medium">Key facts</dt>
          <dd>{v.key_facts.join(" · ")}</dd>
        </dl>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          <Labeled label="Diagnosis">
            <input value={v.diagnosis} onChange={(e) => setD({ ...v, diagnosis: e.target.value })} maxLength={300} className={input} />
          </Labeled>
          <LinesField label="Differentials (one per line)" value={v.differentials} onChange={(x) => setD({ ...v, differentials: x })} />
          <LinesField label="Key facts to elicit (one per line)" value={v.key_facts} onChange={(x) => setD({ ...v, key_facts: x })} />
          <LinesField
            label="Expected communication steps (one per line)"
            value={v.communication_steps}
            onChange={(x) => setD({ ...v, communication_steps: x })}
          />
          <Labeled label="Management">
            <textarea value={v.management} onChange={(e) => setD({ ...v, management: e.target.value })} maxLength={1500} className={`${area} min-h-32`} />
          </Labeled>
        </div>
      )}
    </Section>
  );
}

function ChecklistEditor({ c, s, save }: { c: CaseFull; s: CaseSeed; save: (patch: Partial<CaseSeed>) => Promise<void> }) {
  const caseIds = new Set(s.checklist_extra.map((i) => i.id));
  const template = c.checklist.filter((i) => !caseIds.has(i.id));
  return (
    <div className="space-y-2">
      <ListEditor
        title="Checklist items of this patient"
        help={`Added to the conversation type's checklist (${template.length} items, shown below). Weight 1 to 3.`}
        items={s.checklist_extra}
        empty={{ id: "", text_en: "", text_de: "", weight: 2 as 1 | 2 | 3 }}
        save={(items) =>
          save({
            checklist_extra: items.map((it, i, all) => ({
              ...it,
              id: it.id || slug(it.text_en, all.filter((_, j) => j !== i).map((x) => x.id)),
              // German text is required by the format; until it is translated, the English one stands in.
              text_de: it.text_de || it.text_en,
            })),
          })
        }
        summary={(it) => `Weight ${it.weight}: ${it.text_en}`}
        render={(it, set) => (
          <div className="grid gap-2 sm:grid-cols-[1fr_7rem]">
            <input value={it.text_en} onChange={(e) => set({ ...it, text_en: e.target.value })} maxLength={300} placeholder="What the student should do" className={input} />
            <select value={it.weight} onChange={(e) => set({ ...it, weight: Number(e.target.value) as 1 | 2 | 3 })} className={input} aria-label="Weight">
              <option value={1}>Weight 1</option>
              <option value={2}>Weight 2</option>
              <option value={3}>Weight 3</option>
            </select>
          </div>
        )}
      />
      <details className="px-1 text-sm text-muted-foreground">
        <summary className="cursor-pointer">Checklist of the conversation type (shared, not edited here)</summary>
        <ul className="mt-2 list-disc pl-5">
          {template.map((i) => (
            <li key={i.id}>
              {i.text_en} <span className="text-xs">(weight {i.weight})</span>
            </li>
          ))}
        </ul>
      </details>
    </div>
  );
}

function RecordsEditor({ c, s, save }: { c: CaseFull; s: CaseSeed; save: (patch: Partial<CaseSeed>) => Promise<void> }) {
  const media = useQuery({ queryKey: ["case-media", c.id], queryFn: () => api.caseMedia(c.id) });
  // All files of each record (PDF report, images), in their order.
  const filesOf = new Map<string, CaseMedia[]>();
  for (const m of media.data ?? []) {
    if (m.kind !== "scan" || !m.record_id) continue;
    filesOf.set(m.record_id, [...(filesOf.get(m.record_id) ?? []), m]);
  }
  return (
    <div className="space-y-2">
      <ListEditor
        title="Earlier records"
        help="For returning patients: earlier visits, letters, results. Each record can have a scan. Results of this visit are shown only after the call."
        items={s.records}
        empty={{ id: "", when: "", kind: "letter" as ChartItem["kind"], title: "", content: "" }}
        save={(records) =>
          save({
            records: records.map((r, i, all) => (r.id ? r : { ...r, id: slug(r.title, all.filter((_, j) => j !== i).map((x) => x.id)) })),
          })
        }
        summary={(r) =>
          `${r.after_call ? "After the call · " : ""}${folderOf(r)} · ${r.when}: ${r.title}${
            filesOf.get(r.id)?.length ? ` (${filesOf.get(r.id)!.length} file${filesOf.get(r.id)!.length > 1 ? "s" : ""})` : ""
          }`
        }
        render={(r, set) => (
          <div className="space-y-2">
            <input value={r.when} onChange={(e) => set({ ...r, when: e.target.value })} maxLength={60} placeholder="When, e.g. 6 months ago" className={input} />
            <DocFields d={r} set={set} />
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={!!r.after_call} onChange={(e) => set({ ...r, after_call: e.target.checked })} />
              Result of this visit: the student sees it only after the call, the patient does not know it
            </label>
            {!r.after_call && (
              <label className="block text-sm">
                <span className="font-medium">What the patient remembers</span>
                <textarea
                  value={r.patient_memory ?? ""}
                  onChange={(e) => set({ ...r, patient_memory: e.target.value.trim() ? e.target.value : null })}
                  maxLength={800}
                  placeholder="In plain words, e.g. 'Broke my left wrist in 2017, six weeks in a cast.' The patient talks about it when asked."
                  className={`${area} mt-1`}
                />
              </label>
            )}
            {!r.id && <p className="text-xs text-muted-foreground">Save first, then add files to this record.</p>}
          </div>
        )}
      />
      {s.records.length > 0 && (
        <div className="rounded-2xl border bg-card p-5">
          <h3 className="font-semibold">Files of the records</h3>
          <p className="text-sm text-muted-foreground">
            The documents students open in the patient file: PDF reports and images (X-ray, CT, ECG, photos).
          </p>
          {media.isLoading && <p className="mt-3 text-sm text-muted-foreground">Loading files…</p>}
          {media.error && <p className="mt-3 text-sm text-destructive">{errorText(media.error)}</p>}
          <ul className="mt-3 space-y-3">
            {s.records.map((r) => (
              <li key={r.id}>
                <RecordFiles caseId={c.id} recordId={r.id} title={r.title} when={r.when} files={filesOf.get(r.id) ?? []} />
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function RecordFiles({
  caseId,
  recordId,
  title,
  when,
  files,
}: {
  caseId: string;
  recordId: string;
  title: string;
  when: string;
  files: CaseMedia[];
}) {
  const queryClient = useQueryClient();
  const ref = useRef<HTMLInputElement>(null);
  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["case-media", caseId] });
    void queryClient.invalidateQueries({ queryKey: ["admin-case", caseId] });
  };
  const add = useMutation({
    mutationFn: (file: File) => api.addCaseMedia(caseId, file, { kind: "scan", title: fileTitle(file, title), record_id: recordId }),
    onSuccess: refresh,
  });
  return (
    <div className="rounded-xl border p-3 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="min-w-0 font-medium">
          {title} <span className="font-normal text-muted-foreground">· {when}</span>
        </p>
        <input
          ref={ref}
          type="file"
          accept={DOCUMENT_ACCEPT}
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) add.mutate(f);
            e.target.value = "";
          }}
        />
        <Button size="sm" variant="outline" onClick={() => ref.current?.click()} disabled={add.isPending}>
          <Upload aria-hidden className="size-3.5" />
          {add.isPending ? "Uploading…" : "Add a file"}
        </Button>
      </div>
      {add.error && <p className="mt-1 text-destructive">{errorText(add.error)}</p>}
      {files.length === 0 ? (
        <p className="mt-2 text-xs text-muted-foreground">No files yet. Add the PDF report or an image.</p>
      ) : (
        <ul className="mt-2 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {files.map((f) => (
            <li key={f.id}>
              <FileTile caseId={caseId} file={f} onChanged={refresh} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

const DOCUMENT_ACCEPT = "application/pdf,image/png,image/jpeg,image/webp";

function fileTitle(file: File, recordTitle: string): string {
  return file.type === "application/pdf" ? `${recordTitle} (PDF)` : file.name.replace(/\.[a-z0-9]+$/i, "").slice(0, 150) || recordTitle;
}

/** One file of a record: preview (image or PDF), open, replace, remove. */
function FileTile({ caseId, file, onChanged }: { caseId: string; file: CaseMedia; onChanged: () => void }) {
  const ref = useRef<HTMLInputElement>(null);
  const pdf = file.content_type === "application/pdf";
  const replace = useMutation({ mutationFn: (f: File) => api.replaceCaseMediaFile(caseId, file.id, f), onSuccess: onChanged });
  const remove = useMutation({ mutationFn: () => api.deleteCaseMedia(caseId, file.id), onSuccess: onChanged });
  const error = replace.error ?? remove.error;
  return (
    <div className="flex gap-2 rounded-lg border bg-muted/30 p-2">
      <a
        href={file.url}
        target="_blank"
        rel="noreferrer"
        className="grid h-16 w-14 shrink-0 place-items-center overflow-hidden rounded-md border bg-white"
        title="Open in a new tab"
      >
        {pdf ? (
          <span className="flex flex-col items-center text-[10px] font-semibold text-destructive">
            <FileText aria-hidden className="size-6" />
            PDF
          </span>
        ) : (
          // eslint-disable-next-line @next/next/no-img-element -- signed link to a local file
          <img src={file.url} alt={file.title} className="size-full object-cover" />
        )}
      </a>
      <div className="min-w-0 flex-1">
        <p className="truncate text-xs font-medium" title={file.title}>
          {file.title}
        </p>
        <p className="text-[11px] text-muted-foreground">
          {pdf ? "PDF" : "Image"} · {Math.max(1, Math.round(file.size / 1024))} KB
        </p>
        <input
          ref={ref}
          type="file"
          accept={pdf ? "application/pdf" : "image/png,image/jpeg,image/webp"}
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) replace.mutate(f);
            e.target.value = "";
          }}
        />
        <div className="mt-1 flex gap-1">
          <Button size="xs" variant="outline" onClick={() => ref.current?.click()} disabled={replace.isPending} title="Replace the file">
            <RefreshCw aria-hidden className="size-3" />
            {replace.isPending ? "…" : "Replace"}
          </Button>
          <Button
            size="xs"
            variant="ghost"
            onClick={() => window.confirm(`Remove "${file.title}"?`) && remove.mutate()}
            disabled={remove.isPending}
            aria-label={`Remove ${file.title}`}
            title="Remove"
          >
            <Trash2 aria-hidden className="size-3 text-destructive" />
          </Button>
        </div>
        {error && <p className="text-[11px] text-destructive">{errorText(error)}</p>}
      </div>
    </div>
  );
}
