"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type SharePurpose } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { errorText } from "@/components/auth/auth-form";

const STATUS = { open: "Waiting", answered: "Reviewed", declined: "Declined", withdrawn: "Withdrawn" } as const;

/** Share a finished conversation with a tutor, for feedback or as an exam. */
export function ShareWithTutor({ sessionId }: { sessionId: string }) {
  const queryClient = useQueryClient();
  const [query, setQuery] = useState("");
  const [purpose, setPurpose] = useState<SharePurpose>("feedback");
  const shares = useQuery({ queryKey: ["shares", sessionId], queryFn: () => api.shares(sessionId) });
  const tutors = useQuery({ queryKey: ["tutors", query], queryFn: () => api.tutors(query) });
  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["shares", sessionId] });
  const share = useMutation({ mutationFn: (id: string) => api.share(sessionId, id, purpose), onSuccess: refresh });
  const withdraw = useMutation({ mutationFn: (id: string) => api.withdrawShare(sessionId, id), onSuccess: refresh });
  const asked = new Set((shares.data ?? []).filter((s) => s.status === "open" || s.status === "answered").map((s) => s.reviewer_id));

  return (
    <section id="tutors" className="rounded-2xl border bg-card p-5">
      <h2 className="font-semibold">Share with a tutor</h2>
      <p className="mt-1 text-sm text-muted-foreground">
        The tutor sees the transcript, the case and the AI feedback, and answers with a comment. As an exam, their
        score counts: 70 or more marks the patient as done.
      </p>

      {(shares.data ?? []).length > 0 && (
        <ul className="mt-3 divide-y rounded-lg border text-sm">
          {shares.data!.map((s) => (
            <li key={s.id} className="p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-medium">
                  {s.reviewer_name ?? "Removed account"} · {s.purpose === "exam" ? "Exam" : "Feedback"}
                </span>
                <span className="text-muted-foreground">
                  {STATUS[s.status]}
                  {s.exam_score !== null && ` · score ${s.exam_score}`}
                  {s.rating !== null && ` · ${s.rating} of 5 stars`}
                </span>
              </div>
              {s.feedback && <p className="mt-2 whitespace-pre-line">{s.feedback}</p>}
              {s.status === "open" && (
                <Button size="sm" variant="ghost" className="mt-1 px-0" onClick={() => withdraw.mutate(s.id)}>
                  Withdraw
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}

      <div className="mt-4 flex flex-wrap items-center gap-3 text-sm">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search tutors by name or email"
          className="h-8 min-w-56 flex-1 rounded-md border bg-background px-2"
        />
        <label className="flex items-center gap-2">
          <input type="radio" checked={purpose === "feedback"} onChange={() => setPurpose("feedback")} />
          For feedback
        </label>
        <label className="flex items-center gap-2">
          <input type="radio" checked={purpose === "exam"} onChange={() => setPurpose("exam")} />
          As an exam
        </label>
      </div>
      <ul className="mt-2 space-y-1 text-sm">
        {tutors.data?.length === 0 && <li className="text-muted-foreground">No tutor found.</li>}
        {tutors.data?.map((t) => (
          <li key={t.id} className="flex items-center justify-between gap-2">
            <span>
              {t.name} <span className="text-muted-foreground">{t.email}</span>
            </span>
            <Button size="sm" variant="outline" disabled={share.isPending || asked.has(t.id)} onClick={() => share.mutate(t.id)}>
              {asked.has(t.id) ? "Shared" : "Share"}
            </Button>
          </li>
        ))}
      </ul>
      {(share.error || withdraw.error) && (
        <p className="mt-2 text-sm text-destructive">{errorText(share.error ?? withdraw.error)}</p>
      )}
    </section>
  );
}
