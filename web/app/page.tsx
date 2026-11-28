"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowRight, Shuffle, Target } from "lucide-react";
import { api, type CaseProgress, type CaseSummary } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { Button, buttonVariants } from "@/components/ui/button";
import { PatientAvatar } from "@/components/cases/patient-avatar";
import { Difficulty, ScoreRing, SpecialtyTag } from "@/components/cases/case-meta";
import { StartHere } from "@/components/videos/start-here";

/** Personal dashboard: welcome, progress, next patients, recent conversations. */
export default function HomePage() {
  const router = useRouter();
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: 60_000 });
  const progress = useQuery({ queryKey: ["case-progress"], queryFn: api.caseProgress });
  const cases = useQuery({ queryKey: ["cases", "", ""], queryFn: () => api.listCases({}) });
  const random = useMutation({
    mutationFn: () => api.randomCase({}),
    onSuccess: ({ id }) => router.push(`/cases/${id}`),
  });
  const byCase = new Map((progress.data ?? []).map((p) => [p.case_id, p]));
  const all = cases.data ?? [];
  const done = all.filter((c) => byCase.get(c.id)?.done);
  // Tried but not passed first: those are the ones to come back to.
  const open = all
    .filter((c) => !byCase.get(c.id)?.done)
    .sort((a, b) => (byCase.get(b.id)?.attempts ?? 0) - (byCase.get(a.id)?.attempts ?? 0));
  const firstName = me.data?.name?.split(" ")[0];

  return (
    <div className="mx-auto max-w-6xl space-y-10 px-6 py-8 sm:py-10">
      <section className="overflow-hidden rounded-3xl border bg-card">
        {/* eslint-disable-next-line @next/next/no-img-element -- static brand image */}
        <img
          src="/brand/medime-hero.webp"
          alt="MediMe: a doctor and a patient in conversation. Your Health, Our Priority."
          className="aspect-[16/7] w-full object-cover object-[50%_35%]"
        />
        <div className="flex flex-col gap-5 p-6 sm:flex-row sm:items-end sm:justify-between sm:p-8">
          <div>
            <p className="text-sm font-medium text-primary">Communication training</p>
            <h1 className="mt-1 text-3xl font-bold sm:text-4xl">{firstName ? `Hello, ${firstName}` : "Talk to patients"}</h1>
            <p className="mt-2 max-w-xl text-muted-foreground">
              Read the patient file, talk to the patient by video call, then see what went well and what to try next time.
            </p>
          </div>
          <div className="flex shrink-0 flex-wrap gap-3">
            <Link href="/cases" className={buttonVariants({ size: "lg" })}>
              Pick a patient
              <ArrowRight aria-hidden className="size-4" />
            </Link>
            <Button variant="outline" size="lg" onClick={() => random.mutate()} disabled={random.isPending}>
              <Shuffle aria-hidden className="size-4" />
              Random patient
            </Button>
          </div>
        </div>
      </section>

      {cases.data && progress.data && (
        <section className="grid gap-4 lg:grid-cols-[280px_1fr]">
          <div className="flex items-center gap-5 rounded-2xl border bg-card p-5 lg:flex-col lg:items-start">
            <ScoreRing score={all.length ? Math.round((done.length / all.length) * 100) : 0} pass={100} size={84} label={`${done.length}/${all.length}`} />
            <div>
              <p className="text-2xl font-bold">
                {done.length} <span className="text-base font-normal text-muted-foreground">of {all.length} patients done</span>
              </p>
              <p className="mt-1 text-sm text-muted-foreground">A patient counts as done at a score of 70 or more.</p>
            </div>
          </div>
          <div>
            <div className="flex items-baseline justify-between gap-3">
              <h2 className="text-lg font-semibold">{open.length ? "Next patients" : "All patients done"}</h2>
              <Link href="/cases?open=1" className="text-sm font-medium text-primary hover:underline">
                All open patients
              </Link>
            </div>
            <ul className="mt-3 grid gap-3 sm:grid-cols-2">
              {(open.length ? open : done).slice(0, 4).map((c) => (
                <li key={c.id}>
                  <MiniCard c={c} progress={byCase.get(c.id)} />
                </li>
              ))}
            </ul>
          </div>
        </section>
      )}

      <ProgressSummary />
      <RecentConversations />
      <StartHere />
    </div>
  );
}

function MiniCard({ c, progress }: { c: CaseSummary; progress?: CaseProgress }) {
  return (
    <Link
      href={`/cases/${c.id}`}
      className="flex h-full items-center gap-3 rounded-2xl border bg-card p-3 transition hover:border-primary/40 hover:shadow-sm focus-visible:outline-2 focus-visible:outline-offset-2"
    >
      <PatientAvatar caseId={c.id} name={c.patient_name} size="md" />
      <span className="min-w-0 flex-1">
        <SpecialtyTag c={c} />
        <span className="mt-0.5 block truncate font-medium">{c.title}</span>
        <span className="mt-0.5 flex items-center gap-2 text-xs text-muted-foreground">
          {c.patient_name}, {c.patient_age}
          <Difficulty level={c.difficulty} />
        </span>
      </span>
      {progress && progress.attempts > 0 && progress.best_score !== null && (
        <ScoreRing score={progress.best_score} size={40} />
      )}
    </Link>
  );
}

function RecentConversations() {
  const sessions = useQuery({ queryKey: ["my-patient-sessions"], queryFn: api.myPatientSessions });
  if (!sessions.data?.length) return null;
  return (
    <section>
      <h2 className="text-lg font-semibold">Your recent conversations</h2>
      <ul className="mt-3 divide-y overflow-hidden rounded-2xl border bg-card">
        {sessions.data.slice(0, 5).map((s) => (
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

/** A short look at the Progress page: average and the one area to work on next. */
function ProgressSummary() {
  const insights = useQuery({ queryKey: ["insights"], queryFn: api.insights });
  const d = insights.data;
  if (!d || d.calls_graded === 0) return null;
  const next = d.weaknesses[0];
  return (
    <section className="flex flex-col gap-4 rounded-2xl border bg-card p-5 sm:flex-row sm:items-center">
      <div className="flex items-center gap-4">
        {d.average_score !== null && <ScoreRing score={d.average_score} size={64} />}
        <div>
          <p className="font-semibold">Your progress</p>
          <p className="text-sm text-muted-foreground">
            Average of {d.calls_graded} graded conversation{d.calls_graded === 1 ? "" : "s"}
          </p>
        </div>
      </div>
      {next && (
        <p className="flex flex-1 items-start gap-2 text-sm sm:border-l sm:pl-4">
          <Target aria-hidden className="mt-0.5 size-4 shrink-0 text-coral" />
          <span>
            <span className="font-medium">Work on next: {next.label}.</span>{" "}
            <span className="text-muted-foreground">{next.advice}</span>
          </span>
        </p>
      )}
      <Link href="/progress" className={buttonVariants({ variant: "outline" })}>
        See progress
      </Link>
    </section>
  );
}
