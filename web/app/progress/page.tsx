"use client";

import { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, CircleCheck, Target, TrendingUp } from "lucide-react";
import { api, type Insights } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { errorText } from "@/components/auth/auth-form";

/** How the student is doing over time: trend, skill areas, strengths and what to work on. */
export default function ProgressPage() {
  const insights = useQuery({ queryKey: ["insights"], queryFn: api.insights });
  const progress = useQuery({ queryKey: ["case-progress"], queryFn: api.caseProgress });
  const d = insights.data;
  const done = (progress.data ?? []).filter((p) => p.done).length;

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-6 py-8 sm:py-10">
      <div>
        <h1 className="text-3xl font-bold">Progress</h1>
        <p className="mt-2 text-muted-foreground">
          How your conversations went over time, what you do well and what to work on next. Based on the feedback of
          your graded conversations and practice answers.
        </p>
      </div>
      {insights.error && <p className="text-sm text-destructive">{errorText(insights.error)}</p>}
      {insights.isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      {d && d.calls_graded === 0 && (
        <div className="rounded-2xl border bg-card p-6 text-sm">
          <p className="font-medium">No graded conversations yet.</p>
          <p className="mt-1 text-muted-foreground">
            Talk to a patient and press &ldquo;Get feedback&rdquo; afterwards; your progress builds up here.
          </p>
          <Link href="/cases" className="mt-3 inline-flex items-center gap-1 font-medium text-primary hover:underline">
            Pick a patient <ArrowRight aria-hidden className="size-4" />
          </Link>
        </div>
      )}
      {d && d.calls_graded > 0 && (
        <>
          <section className="grid gap-3 sm:grid-cols-4">
            <Stat label="Graded conversations" value={String(d.calls_graded)} />
            <Stat label="Average score" value={d.average_score !== null ? String(d.average_score) : "–"} />
            <Stat label="Key facts found" value={d.key_facts_average !== null ? `${d.key_facts_average} %` : "–"} />
            <Stat label="Patients done" value={progress.data ? `${done} of ${progress.data.length}` : "–"} />
          </section>

          <section className="rounded-2xl border bg-card p-5">
            <h2 className="flex items-center gap-2 font-semibold">
              <TrendingUp aria-hidden className="size-5 text-primary" />
              Score over time
            </h2>
            <p className="text-sm text-muted-foreground">Each point is a graded conversation; 70 or more marks a patient done.</p>
            <TrendChart points={d.trend} />
          </section>

          <div className="grid gap-4 lg:grid-cols-2">
            <section className="rounded-2xl border bg-card p-5">
              <h2 className="flex items-center gap-2 font-semibold">
                <Target aria-hidden className="size-5 text-coral" />
                Work on this next
              </h2>
              {d.weaknesses.length === 0 ? (
                <p className="mt-2 text-sm text-muted-foreground">No weak area yet: every area you were graded on is at 70 or more.</p>
              ) : (
                <ol className="mt-3 space-y-4">
                  {d.weaknesses.map((w) => (
                    <li key={w.key} className="text-sm">
                      <p className="flex items-center justify-between gap-2 font-medium">
                        {w.label}
                        <span className="text-xs font-normal text-muted-foreground">{w.score} %</span>
                      </p>
                      <p className="mt-1 text-muted-foreground">{w.advice}</p>
                      {w.practise && (
                        <Link
                          href={`/cases/${w.practise.case_id}`}
                          className="mt-1 inline-flex items-center gap-1 font-medium text-primary hover:underline"
                        >
                          Practise with &ldquo;{w.practise.title}&rdquo; <ArrowRight aria-hidden className="size-3.5" />
                        </Link>
                      )}
                    </li>
                  ))}
                </ol>
              )}
            </section>
            <section className="rounded-2xl border bg-card p-5">
              <h2 className="flex items-center gap-2 font-semibold">
                <CircleCheck aria-hidden className="size-5 text-success" />
                What you do well
              </h2>
              {d.strengths.length === 0 ? (
                <p className="mt-2 text-sm text-muted-foreground">Your strengths show here once an area reaches 70 or more.</p>
              ) : (
                <ul className="mt-3 space-y-3 text-sm">
                  {d.strengths.map((s) => (
                    <li key={s.key}>
                      <p className="flex items-center justify-between gap-2 font-medium">
                        {s.label}
                        <span className="text-xs font-normal text-muted-foreground">{s.score} %</span>
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>

          <section className="rounded-2xl border bg-card p-5">
            <h2 className="font-semibold">Skill areas</h2>
            <p className="text-sm text-muted-foreground">
              Share of checklist points met in each area (partly counts half); recent conversations count more.
            </p>
            <ul className="mt-4 space-y-3">
              {d.areas.map((a) => (
                <li key={a.key} className="grid grid-cols-[minmax(0,14rem)_1fr_3rem] items-center gap-3 text-sm">
                  <span className="truncate" title={a.label}>
                    {a.label}
                  </span>
                  <span className="h-2.5 overflow-hidden rounded-full bg-muted" aria-hidden>
                    <span className="block h-full rounded-full bg-primary" style={{ width: `${a.score}%` }} />
                  </span>
                  <span className="text-right tabular-nums">
                    {a.score} %<span className="sr-only"> ({a.items} points rated)</span>
                  </span>
                </li>
              ))}
            </ul>
          </section>
        </>
      )}

      {d && d.practice_count > 0 && (
        <section className="rounded-2xl border bg-card p-5 text-sm">
          <h2 className="font-semibold">Practice answers</h2>
          <p className="mt-1 text-muted-foreground">
            {d.practice_count} answer{d.practice_count === 1 ? "" : "s"}, average rating {d.practice_average} of 5.{" "}
            <Link href="/history" className="font-medium text-primary hover:underline">
              See them in History
            </Link>
          </p>
          <ul className="mt-3 flex flex-wrap gap-1.5" aria-label="Ratings, oldest first">
            {d.practice_trend.map((p, i) => (
              <li
                key={i}
                title={`${formatDate(p.created_at)}: ${p.rating} of 5`}
                className="grid size-7 place-items-center rounded-md bg-teal-soft text-xs font-medium text-primary"
              >
                {p.rating}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border bg-card p-4">
      <p className="text-sm text-muted-foreground">{label}</p>
      <p className="mt-1 text-2xl font-bold tabular-nums">{value}</p>
    </div>
  );
}

/** One series: score per graded conversation, with the pass mark as a dashed line. */
function TrendChart({ points }: { points: Insights["trend"] }) {
  const [hover, setHover] = useState<number | null>(null);
  const [table, setTable] = useState(false);
  const W = 640;
  const H = 220;
  const pad = { l: 36, r: 16, t: 12, b: 28 };
  const x = (i: number) => pad.l + (points.length === 1 ? (W - pad.l - pad.r) / 2 : (i * (W - pad.l - pad.r)) / (points.length - 1));
  const y = (v: number) => pad.t + ((100 - v) * (H - pad.t - pad.b)) / 100;
  const path = points.map((p, i) => `${i ? "L" : "M"}${x(i)},${y(p.score)}`).join(" ");
  const h = hover !== null ? points[hover] : null;

  return (
    <div className="mt-3">
      <div className="relative">
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={`Score over ${points.length} conversations`}>
          {[0, 50, 100].map((v) => (
            <g key={v}>
              <line x1={pad.l} x2={W - pad.r} y1={y(v)} y2={y(v)} className="stroke-border" strokeWidth={1} />
              <text x={pad.l - 8} y={y(v) + 4} textAnchor="end" className="fill-muted-foreground text-[11px]">
                {v}
              </text>
            </g>
          ))}
          <line x1={pad.l} x2={W - pad.r} y1={y(70)} y2={y(70)} className="stroke-muted-foreground" strokeDasharray="4 4" strokeWidth={1} />
          <text x={pad.l + 4} y={y(70) - 5} textAnchor="start" className="fill-muted-foreground text-[11px]">
            pass 70
          </text>
          {points.length > 1 && <path d={path} fill="none" className="stroke-primary" strokeWidth={2} strokeLinejoin="round" />}
          {hover !== null && <line x1={x(hover)} x2={x(hover)} y1={pad.t} y2={H - pad.b} className="stroke-border" />}
          {points.map((p, i) => (
            <g key={p.session_id}>
              <circle cx={x(i)} cy={y(p.score)} r={5} className="fill-primary stroke-card" strokeWidth={2} />
              {/* Larger invisible hit target than the mark. */}
              <circle
                cx={x(i)}
                cy={y(p.score)}
                r={14}
                fill="transparent"
                onMouseEnter={() => setHover(i)}
                onMouseLeave={() => setHover(null)}
                onFocus={() => setHover(i)}
                onBlur={() => setHover(null)}
                tabIndex={0}
                aria-label={`${p.case_title}, ${formatDate(p.started_at)}: ${p.score}`}
              />
            </g>
          ))}
          {points.length > 0 && (
            <>
              <text x={x(0)} y={H - 8} textAnchor="start" className="fill-muted-foreground text-[11px]">
                {formatDate(points[0].started_at)}
              </text>
              {points.length > 1 && (
                <text x={x(points.length - 1)} y={H - 8} textAnchor="end" className="fill-muted-foreground text-[11px]">
                  {formatDate(points[points.length - 1].started_at)}
                </text>
              )}
            </>
          )}
        </svg>
        {h && hover !== null && (
          <div
            className="pointer-events-none absolute -translate-x-1/2 -translate-y-full rounded-lg border bg-popover px-2.5 py-1.5 text-xs shadow-md"
            style={{ left: `${(x(hover) / W) * 100}%`, top: `${(y(h.score) / H) * 100}%` }}
          >
            <p className="font-medium">{h.case_title}</p>
            <p className="text-muted-foreground">
              {formatDate(h.started_at)} · score {h.score}
            </p>
          </div>
        )}
      </div>
      <button type="button" onClick={() => setTable((v) => !v)} className="mt-1 text-xs text-muted-foreground underline underline-offset-2">
        {table ? "Hide the table" : "Show as table"}
      </button>
      {table && (
        <table className="mt-2 w-full text-left text-sm">
          <thead className="text-xs text-muted-foreground">
            <tr>
              <th className="py-1 font-medium">Date</th>
              <th className="py-1 font-medium">Patient</th>
              <th className="py-1 text-right font-medium">Score</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {points.map((p) => (
              <tr key={p.session_id}>
                <td className="py-1">{formatDate(p.started_at)}</td>
                <td className="py-1">
                  <Link href={`/cases/session/${p.session_id}`} className="hover:underline">
                    {p.case_title}
                  </Link>
                </td>
                <td className="py-1 text-right tabular-nums">{p.score}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

