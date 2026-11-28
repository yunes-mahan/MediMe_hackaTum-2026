"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { api, QUESTION_TYPES, type Progress, type ProgressType } from "@/lib/api";
import { buttonVariants } from "@/components/ui/button";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

const TYPE_LABEL: Record<ProgressType, string> = { ...QUESTION_TYPES, other: "Other" };
const PHASES: { key: keyof Progress["phases"]; label: string }[] = [
  { key: "introduction", label: "Introduction" },
  { key: "delivery", label: "Delivery" },
  { key: "candidate_questions", label: "Your questions" },
];

export default function ProgressPage() {
  const progress = useQuery({ queryKey: ["progress"], queryFn: api.progress });
  const p = progress.data;

  return (
    <div className="mx-auto max-w-4xl px-6 py-10">
      <h1 className="text-2xl font-bold tracking-tight">Progress</h1>
      <p className="mt-2 text-muted-foreground">
        Built from the AI reports of the live interviews you still keep. Deleted or expired interviews do not count.
      </p>

      {progress.isLoading && <p className="mt-8 text-sm text-muted-foreground">Loading…</p>}
      {progress.error && <p className="mt-8 text-sm text-destructive">{(progress.error as Error).message}</p>}
      {p && p.interviews === 0 && (
        <div className="mt-8 rounded-lg border p-6 text-sm">
          <p>No live interview with an AI report yet. Your weak spots show up here after your first one.</p>
          <Link href="/interview" className={cn(buttonVariants({ size: "sm" }), "mt-4")}>
            Start a live interview
          </Link>
        </div>
      )}
      {p && p.interviews > 0 && <Dashboard p={p} />}
    </div>
  );
}

function Dashboard({ p }: { p: Progress }) {
  const weakest = p.by_type.find((t) => t.type === p.weakest_type);
  return (
    <>
      {!p.reliable && (
        <p className="mt-6 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200">
          Based on {p.interviews} {p.interviews === 1 ? "interview" : "interviews"}. At least 3 give a reliable picture.
        </p>
      )}

      <section className="mt-6 grid gap-3 sm:grid-cols-3">
        <Stat label="Interviews" value={String(p.interviews)} />
        <Stat label="Questions answered" value={String(p.questions_answered)} />
        <Stat
          label="Weak spot"
          value={weakest ? TYPE_LABEL[weakest.type] : "Not enough answers"}
          detail={weakest?.score != null ? `${weakest.score.toFixed(1)} of 5` : undefined}
        />
      </section>

      <Section title="By question type">
        <ul className="space-y-4">
          {p.by_type.map((t) => (
            <li key={t.type}>
              <div className="flex flex-wrap items-baseline gap-x-3 text-sm">
                <span className="font-medium">{TYPE_LABEL[t.type]}</span>
                {t.type === p.weakest_type && (
                  <span className="rounded-full bg-destructive/10 px-2 text-xs font-medium text-destructive">
                    Weak spot
                  </span>
                )}
                <span className="text-xs text-muted-foreground">
                  {t.answered} {t.answered === 1 ? "answer" : "answers"}
                  {t.relevance != null &&
                    t.quality != null &&
                    ` · relevance ${t.relevance.toFixed(1)} · quality ${t.quality.toFixed(1)}`}
                </span>
              </div>
              <Bar value={t.score} weak={t.type === p.weakest_type} />
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Interview phases">
        <ul className="space-y-4">
          {PHASES.map(({ key, label }) => (
            <li key={key}>
              <span className="text-sm font-medium">{label}</span>
              <Bar value={p.phases[key]} />
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Overall score over time">
        <Trend points={p.trend} />
      </Section>

      {p.lowest.length > 0 && (
        <Section title="Lowest-scored answers">
          <ul className="divide-y rounded-lg border">
            {p.lowest.map((q, i) => (
              <li key={`${q.session_id}-${i}`}>
                <Link
                  href={`/history/${encodeURIComponent(q.session_id)}`}
                  className="block p-4 text-sm hover:bg-muted/50"
                >
                  <p className="font-medium">{q.question_text}</p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {TYPE_LABEL[q.type]} · {[q.company_name, formatDate(q.started_at)].filter(Boolean).join(" · ")} ·
                    relevance {q.relevance} · quality {q.quality}
                  </p>
                </Link>
              </li>
            ))}
          </ul>
        </Section>
      )}
    </>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-10">
      <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-muted-foreground">{title}</h2>
      {children}
    </section>
  );
}

function Stat({ label, value, detail }: { label: string; value: string; detail?: string }) {
  return (
    <div className="rounded-lg border p-4">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-1 text-xl font-semibold">{value}</p>
      {detail && <p className="text-xs text-muted-foreground">{detail}</p>}
    </div>
  );
}

/** Score 1 to 5 as a bar; the number is written next to it, so the bar itself is decoration. */
function Bar({ value, weak }: { value: number | null; weak?: boolean }) {
  return (
    <div className="mt-1.5 flex items-center gap-3">
      <div aria-hidden className="h-2.5 flex-1 overflow-hidden rounded-full bg-muted">
        {value != null && (
          <div
            className={cn("h-full rounded-full", weak ? "bg-destructive" : "bg-primary")}
            style={{ width: `${(value / 5) * 100}%` }}
          />
        )}
      </div>
      <span className="w-20 text-right text-xs tabular-nums text-muted-foreground">
        {value != null ? `${value.toFixed(1)} of 5` : "No data"}
      </span>
    </div>
  );
}

const W = 600;
const H = 160;
const PAD = 24;

/** Overall score per interview, oldest left. Screen readers get the same values as a list. */
function Trend({ points }: { points: Progress["trend"] }) {
  const x = (i: number) => (points.length === 1 ? W / 2 : PAD + (i * (W - 2 * PAD)) / (points.length - 1));
  const y = (score: number) => H - PAD - ((score - 1) * (H - 2 * PAD)) / 4;
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} aria-hidden className="h-40 w-full text-primary">
        {[1, 2, 3, 4, 5].map((s) => (
          <g key={s}>
            <line x1={PAD} x2={W - PAD} y1={y(s)} y2={y(s)} className="stroke-muted" strokeWidth={1} />
            <text x={4} y={y(s) + 4} className="fill-muted-foreground text-[10px]">
              {s}
            </text>
          </g>
        ))}
        {points.length > 1 && (
          <polyline
            points={points.map((pt, i) => `${x(i)},${y(pt.overall_score)}`).join(" ")}
            fill="none"
            stroke="currentColor"
            strokeWidth={2}
          />
        )}
        {points.map((pt, i) => (
          <circle key={pt.session_id} cx={x(i)} cy={y(pt.overall_score)} r={4} fill="currentColor" />
        ))}
      </svg>
      <ol className="sr-only">
        {points.map((pt) => (
          <li key={pt.session_id}>
            {formatDate(pt.started_at)}
            {pt.company_name && `, ${pt.company_name}`}: {pt.overall_score} of 5
          </li>
        ))}
      </ol>
      <p className="mt-1 text-xs text-muted-foreground">
        {formatDate(points[0].started_at)}
        {points.length > 1 && ` to ${formatDate(points[points.length - 1].started_at)}`}
      </p>
    </div>
  );
}
