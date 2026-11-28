"use client";

import { Suspense } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { CircleCheck, Plus, Shuffle } from "lucide-react";
import { api, ApiError, type CaseProgress, type CaseSummary } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { Button, buttonVariants } from "@/components/ui/button";
import { PatientAvatar } from "@/components/cases/patient-avatar";
import { Difficulty, LanguagePills, ScoreRing, SpecialtyIcon, SpecialtyTag } from "@/components/cases/case-meta";
import { cn } from "@/lib/utils";

export default function CasesPage() {
  return (
    <Suspense fallback={null}>
      <Cases />
    </Suspense>
  );
}

/** Pick a patient: by specialty and communication task, or at random. */
function Cases() {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const specialty = params.get("specialty") ?? "";
  const task = params.get("task") ?? "";
  const specialties = useQuery({ queryKey: ["case-specialties"], queryFn: api.caseSpecialties });
  const tasks = useQuery({ queryKey: ["case-tasks"], queryFn: api.caseTasks });
  const open = params.get("open") === "1";
  const cases = useQuery({ queryKey: ["cases", specialty, task], queryFn: () => api.listCases({ specialty, task }) });
  const progress = useQuery({ queryKey: ["case-progress"], queryFn: api.caseProgress });
  const byCase = new Map((progress.data ?? []).map((p) => [p.case_id, p]));
  const doneCount = (progress.data ?? []).filter((p) => p.done).length;
  const shown = (cases.data ?? []).filter((c) => !open || !byCase.get(c.id)?.done);
  const random = useMutation({
    mutationFn: () => api.randomCase({ specialty, task }),
    onSuccess: ({ id }) => router.push(`/cases/${id}`),
  });

  const setFilter = (key: "specialty" | "task" | "open", value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    router.replace(`${pathname}?${next}`);
  };

  return (
    <div className="mx-auto max-w-6xl px-6 py-8 sm:py-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold">Patients</h1>
          <p className="mt-2 text-muted-foreground">Pick a patient, read the chart, then talk to them as their doctor.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {progress.data && (
            <span className="mr-2 inline-flex items-center gap-1.5 rounded-full bg-success-soft px-3 py-1 text-sm font-medium text-success">
              <CircleCheck aria-hidden className="size-4" />
              {doneCount} of {progress.data.length} done
            </span>
          )}
          <Link href="/cases/add" className={buttonVariants({ variant: "ghost" })}>
            <Plus aria-hidden className="size-4" />
            Add a patient
          </Link>
          <Button variant="outline" onClick={() => random.mutate()} disabled={random.isPending}>
            <Shuffle aria-hidden className="size-4" />
            Random patient
          </Button>
        </div>
      </div>
      {random.error && (
        <p className="mt-2 text-sm text-destructive">
          {random.error instanceof ApiError && random.error.status === 404 ? "No patient matches this choice." : "Could not pick a patient."}
        </p>
      )}

      <div className="mt-6 space-y-3 rounded-2xl border bg-card p-4">
        <Chips
          label="Specialty"
          value={specialty}
          onChange={(v) => setFilter("specialty", v)}
          options={(specialties.data ?? []).map((s) => ({
            value: s.key,
            label: s.name_en,
            count: s.case_count,
            icon: <SpecialtyIcon specialty={s.key} className="size-3.5" />,
          }))}
        />
        <Chips
          label="Conversation"
          value={task}
          onChange={(v) => setFilter("task", v)}
          options={(tasks.data ?? []).map((t) => ({ value: t.key, label: t.name_en }))}
        />
        <label className="flex items-center gap-2 pt-1 text-sm">
          <input
            type="checkbox"
            className="size-4 accent-[var(--primary)]"
            checked={open}
            onChange={(e) => setFilter("open", e.target.checked ? "1" : "")}
          />
          Only patients I have not done yet
        </label>
      </div>

      <section className="mt-6" aria-live="polite">
        {cases.error && <p className="text-sm text-destructive">Could not load the patients.</p>}
        {cases.isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
        {cases.data && shown.length === 0 && <p className="text-sm text-muted-foreground">No patients for this choice.</p>}
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {shown.map((c) => (
            <li key={c.id}>
              <CaseCard c={c} progress={byCase.get(c.id)} />
            </li>
          ))}
        </ul>
      </section>

      <MyConversations />
    </div>
  );
}

function Chips({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: { value: string; label: string; count?: number; icon?: React.ReactNode }[];
}) {
  const chip = (active: boolean) =>
    cn(
      "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-sm transition-colors",
      active
        ? "border-primary bg-primary text-primary-foreground"
        : "bg-background text-muted-foreground hover:border-primary/40 hover:text-foreground",
    );
  return (
    <div role="group" aria-label={label} className="flex flex-wrap items-center gap-2">
      <span className="w-full shrink-0 text-xs font-semibold uppercase tracking-wide text-muted-foreground sm:w-28">
        {label}
      </span>
      <button type="button" className={chip(!value)} aria-pressed={!value} onClick={() => onChange("")}>
        All
      </button>
      {options.map((o) => (
        <button key={o.value} type="button" className={chip(value === o.value)} aria-pressed={value === o.value} onClick={() => onChange(o.value)}>
          {o.icon}
          {o.label}
          {o.count !== undefined && <span className="text-xs opacity-70">{o.count}</span>}
        </button>
      ))}
    </div>
  );
}

function ProgressBadge({ p }: { p?: CaseProgress }) {
  if (!p || p.attempts === 0 || p.best_score === null) return null;
  return (
    <span
      className={cn(
        "rounded-full px-2 py-0.5 text-xs font-medium",
        p.done ? "bg-success-soft text-success" : "bg-warning-soft text-warning",
      )}
    >
      {p.done ? "Done" : "Tried"} · {p.best_score}
    </span>
  );
}

function CaseCard({ c, progress }: { c: CaseSummary; progress?: CaseProgress }) {
  return (
    <Link
      href={`/cases/${c.id}`}
      className="group flex h-full flex-col rounded-2xl border bg-card p-4 transition hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-md focus-visible:outline-2 focus-visible:outline-offset-2"
    >
      <span className="flex items-start gap-3">
        <PatientAvatar caseId={c.id} name={c.patient_name} size="lg" />
        <span className="min-w-0 flex-1">
          <span className="flex items-start justify-between gap-2">
            <SpecialtyTag c={c} />
            <ProgressBadge p={progress} />
          </span>
          <span className="mt-1 block font-semibold leading-snug group-hover:text-primary">{c.title}</span>
          <span className="mt-0.5 block text-sm text-muted-foreground">
            {c.patient_name}, {c.patient_age}
          </span>
        </span>
      </span>
      <span lang={c.language} className="mt-3 line-clamp-3 text-sm text-muted-foreground">
        {c.summary}
      </span>
      <span className="mt-auto flex flex-wrap items-center gap-x-3 gap-y-2 pt-4">
        {c.tasks.map((t) => (
          <span key={t.key} className="rounded-full bg-secondary px-2 py-0.5 text-[11px] font-medium text-secondary-foreground">
            {t.name_en}
          </span>
        ))}
        <Difficulty level={c.difficulty} />
      </span>
      <LanguagePills languages={c.languages} className="mt-2" />
    </Link>
  );
}

/** The student's recent conversations, with their score. */
function MyConversations() {
  const sessions = useQuery({ queryKey: ["my-patient-sessions"], queryFn: api.myPatientSessions });
  if (!sessions.data?.length) return null;
  return (
    <section className="mt-12">
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="text-lg font-semibold">Your conversations</h2>
        <Link href="/history" className="text-sm font-medium text-primary hover:underline">
          All in History
        </Link>
      </div>
      <ul className="mt-3 divide-y overflow-hidden rounded-2xl border bg-card text-sm">
        {sessions.data.slice(0, 10).map((s) => (
          <li key={s.session_id}>
            <Link href={`/cases/session/${s.session_id}`} className="flex items-center gap-3 p-3 hover:bg-muted/50">
              <PatientAvatar caseId={s.case_id} name={s.patient_name} size="sm" />
              <span className="min-w-0 flex-1">
                <span className="block truncate font-medium">{s.case_title}</span>
                <span className="text-xs text-muted-foreground">
                  {s.patient_name} · {formatDate(s.started_at)}
                </span>
              </span>
              {s.score !== null ? (
                <ScoreRing score={s.score} size={40} />
              ) : (
                <span className="text-xs text-muted-foreground">{s.ended ? "No feedback yet" : "Not finished"}</span>
              )}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
