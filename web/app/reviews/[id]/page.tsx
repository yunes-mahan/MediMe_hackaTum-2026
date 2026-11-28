"use client";

import { use, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type ReviewDetail } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { errorText } from "@/components/auth/auth-form";
import { CaseFeedback } from "@/components/cases/case-feedback";
import { MediaPlayer } from "@/components/call/recording-view";

/** Tutors: read the conversation with the case and its solution, then answer. */
export default function ReviewPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const review = useQuery({ queryKey: ["review", id], queryFn: () => api.review(id) });
  if (review.error) {
    return (
      <div className="mx-auto max-w-4xl px-6 py-10 text-sm">
        <p className="text-destructive">{errorText(review.error)}</p>
        <Link href="/reviews" className="underline">
          All reviews
        </Link>
      </div>
    );
  }
  if (!review.data) return <p className="mx-auto max-w-4xl px-6 py-10 text-sm text-muted-foreground">Loading…</p>;
  return <Review r={review.data} />;
}

function Review({ r }: { r: ReviewDetail }) {
  const c = r.case;
  const [showAi, setShowAi] = useState(false);
  return (
    <div className="mx-auto max-w-4xl space-y-8 px-6 py-10">
      <div>
        <Link href="/reviews" className="text-sm text-muted-foreground hover:text-foreground">
          All reviews
        </Link>
        <h1 className="mt-2 text-2xl font-bold tracking-tight">{c.title}</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {r.student_name ?? "Removed account"} · {new Date(r.started_at).toLocaleString()} ·{" "}
          {r.request.purpose === "exam" ? "Exam" : "Feedback"}
        </p>
      </div>

      {r.recording_url && (
        <section>
          <h2 className="text-lg font-semibold">Recording</h2>
          <div className="mt-2">
            <MediaPlayer src={r.recording_url} type={r.recording_type} />
          </div>
        </section>
      )}

      <section>
        <h2 className="text-lg font-semibold">Conversation</h2>
        <div className="mt-2 max-h-[32rem] space-y-2 overflow-auto rounded-lg border bg-muted/30 p-4 text-sm" lang={r.language}>
          {r.transcript.filter((l) => l.text.trim()).map((line) => (
            <p key={line.id}>
              <span className="font-medium">{line.role === "user" ? "Student" : c.patient_name}:</span> {line.text}
            </p>
          ))}
        </div>
      </section>

      <section lang={c.language}>
        <h2 className="text-lg font-semibold">Case solution</h2>
        <dl className="mt-2 space-y-1 text-sm">
          <dt className="font-medium">Diagnosis</dt>
          <dd>{c.solution.diagnosis}</dd>
          <dt className="font-medium">Key facts to elicit</dt>
          <dd>{c.solution.key_facts.join("; ")}</dd>
          <dt className="font-medium">Expected communication steps</dt>
          <dd>{c.solution.communication_steps.join(" · ")}</dd>
        </dl>
      </section>

      <section>
        <Button variant="outline" size="sm" onClick={() => setShowAi((v) => !v)}>
          {showAi ? "Hide the AI feedback" : r.ai_feedback ? `Show the AI feedback (score ${r.ai_feedback.score})` : "No AI feedback yet"}
        </Button>
        {showAi && r.ai_feedback && (
          <div className="mt-4">
            <CaseFeedback sessionId={r.session_id} language={r.ai_feedback.language} initial={r.ai_feedback} />
          </div>
        )}
      </section>

      <AnswerForm r={r} />
    </div>
  );
}

function AnswerForm({ r }: { r: ReviewDetail }) {
  const queryClient = useQueryClient();
  const router = useRouter();
  const exam = r.request.purpose === "exam";
  const [feedback, setFeedback] = useState(r.request.feedback ?? "");
  const [rating, setRating] = useState(r.request.rating ?? 4);
  const [score, setScore] = useState(r.request.exam_score ?? 70);
  const save = useMutation({
    mutationFn: () => api.answerReview(r.session_id, exam ? { feedback, exam_score: score } : { feedback, rating }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["review", r.session_id] });
      void queryClient.invalidateQueries({ queryKey: ["reviews"] });
    },
  });
  const decline = useMutation({
    mutationFn: () => api.declineReview(r.session_id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["reviews"] });
      router.replace("/reviews");
    },
  });

  return (
    <section className="rounded-xl border bg-card p-4">
      <h2 className="font-semibold">{exam ? "Your exam grade" : "Your feedback"}</h2>
      {exam ? (
        <label className="mt-3 flex items-center gap-3 text-sm">
          Score (0 to 100, 70 or more passes)
          <input
            type="number"
            min={0}
            max={100}
            value={score}
            onChange={(e) => setScore(Number(e.target.value))}
            className="h-8 w-24 rounded-md border bg-background px-2"
          />
        </label>
      ) : (
        <label className="mt-3 flex items-center gap-3 text-sm">
          Stars
          <select value={rating} onChange={(e) => setRating(Number(e.target.value))} className="h-8 rounded-md border bg-background px-2">
            {[1, 2, 3, 4, 5].map((n) => (
              <option key={n} value={n}>
                {n} of 5
              </option>
            ))}
          </select>
        </label>
      )}
      <textarea
        value={feedback}
        onChange={(e) => setFeedback(e.target.value)}
        maxLength={5000}
        placeholder="What went well, what to work on"
        className="mt-3 min-h-32 w-full rounded-md border bg-background p-3 text-sm"
      />
      <div className="mt-2 flex flex-wrap items-center gap-3">
        <Button onClick={() => save.mutate()} disabled={save.isPending || !feedback.trim()}>
          {save.isPending ? "Saving…" : r.request.status === "answered" ? "Update" : "Send to the student"}
        </Button>
        {r.request.status === "open" && (
          <Button variant="ghost" onClick={() => decline.mutate()} disabled={decline.isPending}>
            Decline
          </Button>
        )}
        {save.isSuccess && <span className="text-sm">Sent.</span>}
        {(save.error || decline.error) && (
          <span className="text-sm text-destructive">{errorText(save.error ?? decline.error)}</span>
        )}
      </div>
    </section>
  );
}
