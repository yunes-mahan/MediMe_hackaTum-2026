"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Clock, MessageSquareQuote, Star, Trash2, Users, Video } from "lucide-react";
import { api, type MyPatientSession, type PracticeAttempt } from "@/lib/api";
import { formatDateTime, formatDuration } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { errorText } from "@/components/auth/auth-form";
import { PatientAvatar } from "@/components/cases/patient-avatar";
import { ScoreRing } from "@/components/cases/case-meta";
import { cn } from "@/lib/utils";

type Tab = "calls" | "practice";

/** Everything the student did: calls with recording, transcript and feedback, and practice answers. */
export default function HistoryPage() {
  const [tab, setTab] = useState<Tab>("calls");
  const calls = useQuery({ queryKey: ["my-patient-sessions"], queryFn: api.myPatientSessions });
  const practice = useQuery({ queryKey: ["practice-attempts"], queryFn: api.practiceAttempts });
  const settings = useQuery({ queryKey: ["settings"], queryFn: api.getSettings });
  const keep = settings.data?.retention_days;

  return (
    <div className="mx-auto max-w-4xl px-6 py-8 sm:py-10">
      <h1 className="text-3xl font-bold">History</h1>
      <p className="mt-2 text-muted-foreground">
        Your conversations with their recording, transcript and feedback, and your practice answers.{" "}
        {settings.data && (
          <>
            {keep ? `Kept for ${keep} days` : "Kept until you delete them"} (
            <Link href="/account" className="underline underline-offset-2 hover:text-foreground">
              change
            </Link>
            ).
          </>
        )}
      </p>

      <div role="tablist" className="mt-6 inline-flex rounded-xl bg-muted p-1 text-sm">
        {(
          [
            ["calls", "Conversations", calls.data?.length],
            ["practice", "Practice answers", practice.data?.length],
          ] as [Tab, string, number | undefined][]
        ).map(([key, label, count]) => (
          <button
            key={key}
            role="tab"
            type="button"
            aria-selected={tab === key}
            onClick={() => setTab(key)}
            className={cn(
              "rounded-lg px-4 py-1.5 transition-colors",
              tab === key ? "bg-card font-medium shadow-sm" : "text-muted-foreground hover:text-foreground",
            )}
          >
            {label}
            {count !== undefined && <span className="ml-1.5 text-xs opacity-70">{count}</span>}
          </button>
        ))}
      </div>

      <div className="mt-5">
        {tab === "calls" ? (
          <List
            query={calls}
            empty="No conversations yet. Pick a patient and start a call."
            render={(s: MyPatientSession) => <CallItem key={s.session_id} s={s} />}
          />
        ) : (
          <List
            query={practice}
            empty="No practice answers yet. Each patient page has moments to practise."
            render={(a: PracticeAttempt) => <PracticeItem key={a.id} a={a} />}
          />
        )}
      </div>
    </div>
  );
}

function List<T>({
  query,
  empty,
  render,
}: {
  query: { data?: T[]; error: unknown; isLoading: boolean };
  empty: string;
  render: (item: T) => React.ReactNode;
}) {
  if (query.error) return <p className="text-sm text-destructive">{errorText(query.error)}</p>;
  if (query.isLoading) return <p className="text-sm text-muted-foreground">Loading…</p>;
  if (!query.data?.length) return <p className="text-sm text-muted-foreground">{empty}</p>;
  return <ul className="space-y-3">{query.data.map(render)}</ul>;
}

function DeleteButton({ label, onDelete, pending }: { label: string; onDelete: () => void; pending: boolean }) {
  return (
    <Button
      size="icon-sm"
      variant="ghost"
      aria-label={label}
      title={label}
      disabled={pending}
      onClick={() => window.confirm(`${label}? This cannot be undone.`) && onDelete()}
    >
      <Trash2 className="size-4" />
    </Button>
  );
}

function CallItem({ s }: { s: MyPatientSession }) {
  const queryClient = useQueryClient();
  const remove = useMutation({
    mutationFn: () => api.deletePatientSession(s.session_id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["my-patient-sessions"] }),
  });
  return (
    <li className="flex items-center gap-3 rounded-2xl border bg-card p-3">
      <Link href={`/cases/session/${s.session_id}`} className="flex min-w-0 flex-1 items-center gap-3">
        <PatientAvatar caseId={s.case_id} name={s.patient_name} size="md" />
        <span className="min-w-0 flex-1">
          <span className="block truncate font-medium hover:text-primary">{s.case_title}</span>
          <span className="block text-sm text-muted-foreground">
            {s.patient_name} · {formatDateTime(s.started_at)}
          </span>
          <span className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted-foreground">
            {s.duration_ms ? (
              <span className="inline-flex items-center gap-1">
                <Clock aria-hidden className="size-3.5" />
                {formatDuration(s.duration_ms)}
              </span>
            ) : null}
            {s.has_recording && (
              <span className="inline-flex items-center gap-1 text-primary">
                <Video aria-hidden className="size-3.5" />
                Recording
              </span>
            )}
            {s.shares > 0 && (
              <span className="inline-flex items-center gap-1">
                <Users aria-hidden className="size-3.5" />
                Shared with {s.shares} tutor{s.shares === 1 ? "" : "s"}
              </span>
            )}
            {s.end_reason === "patient_left" && <span className="text-destructive">The patient left</span>}
            {!s.ended && <span>Not finished</span>}
          </span>
        </span>
        {s.score !== null ? (
          <ScoreRing score={s.score} size={44} />
        ) : (
          <span className="text-xs text-muted-foreground">{s.ended ? "No feedback yet" : ""}</span>
        )}
      </Link>
      <DeleteButton label="Delete this conversation" pending={remove.isPending} onDelete={() => remove.mutate()} />
      {remove.error && <p className="text-xs text-destructive">{errorText(remove.error)}</p>}
    </li>
  );
}

function PracticeItem({ a }: { a: PracticeAttempt }) {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const remove = useMutation({
    mutationFn: () => api.deletePracticeAttempt(a.id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["practice-attempts"] }),
  });
  const f = a.feedback;
  return (
    <li className="rounded-2xl border bg-card p-4 text-sm">
      <div className="flex items-start gap-3">
        <PatientAvatar caseId={a.case_id} name={a.patient_name ?? "?"} size="sm" />
        <div className="min-w-0 flex-1">
          <Link href={`/cases/${a.case_id}`} className="font-medium hover:text-primary">
            {a.case_title ?? "Patient no longer available"}
          </Link>
          <p className="text-xs text-muted-foreground">{formatDateTime(a.created_at)}</p>
        </div>
        <span className="inline-flex items-center gap-1 text-sm font-medium" aria-label={`Rating ${f.rating} of 5`}>
          <Star aria-hidden className="size-4 fill-warning text-warning" />
          {f.rating}/5
        </span>
        <DeleteButton label="Delete this answer" pending={remove.isPending} onDelete={() => remove.mutate()} />
      </div>
      {a.situation && <p className="mt-3 italic text-muted-foreground">{a.situation}</p>}
      {a.patient_says && (
        <p className="mt-2 w-fit max-w-[90%] rounded-2xl rounded-bl-sm bg-coral-soft px-4 py-2">{a.patient_says}</p>
      )}
      <p className="ml-auto mt-2 w-fit max-w-[90%] rounded-2xl rounded-br-sm bg-teal-soft px-4 py-2">{a.answer}</p>
      <p className="mt-3">{f.comment}</p>
      <Button variant="ghost" size="sm" className="mt-1 px-0" onClick={() => setOpen((v) => !v)}>
        <MessageSquareQuote aria-hidden className="size-3.5" />
        {open ? "Hide details" : "Show details"}
      </Button>
      {open && (
        <div className="mt-2 space-y-2">
          {f.points_met.length > 0 && <p><span className="font-medium text-success">Covered:</span> {f.points_met.join("; ")}</p>}
          {f.points_missed.length > 0 && <p><span className="font-medium">Missed:</span> {f.points_missed.join("; ")}</p>}
          {f.pitfalls_hit.length > 0 && <p><span className="font-medium text-destructive">Pitfalls:</span> {f.pitfalls_hit.join("; ")}</p>}
          <p><span className="font-medium">You could say:</span> &ldquo;{f.better_response}&rdquo;</p>
        </div>
      )}
      {remove.error && <p className="mt-2 text-destructive">{errorText(remove.error)}</p>}
    </li>
  );
}
