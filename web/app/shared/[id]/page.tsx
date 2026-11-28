"use client";

import { use, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError, type SharedDetail } from "@/lib/api";
import { StarPicker, Stars } from "@/components/peer/stars";
import { Button } from "@/components/ui/button";
import { FeedbackPanel } from "@/components/interview/feedback-panel";
import { SavedRecording, Transcript } from "@/components/history/interview-parts";
import { formatDate, formatDuration } from "@/lib/format";

const MIN = 20;
const MAX = 5000;

export default function SharedInterviewPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const detail = useQuery({ queryKey: ["shared", id], queryFn: () => api.sharedInterview(id), retry: false });

  if (detail.isLoading) return <Page><p className="text-sm text-muted-foreground">Loading…</p></Page>;
  if (!detail.data) {
    return (
      <Page>
        <p className="text-sm text-muted-foreground">
          This interview is no longer shared with you. It was withdrawn, declined or deleted.
        </p>
      </Page>
    );
  }
  const d = detail.data;
  const owner = d.owner_name ?? "Your colleague";

  return (
    <Page>
      <h1 className="text-2xl font-bold tracking-tight">
        {[d.company_name, d.role_title].filter(Boolean).join(" · ") || "Interview"}
      </h1>
      <p className="mt-1 text-sm text-muted-foreground">
        {owner}&apos;s interview · {formatDate(d.started_at)}
        {d.duration_ms ? ` · ${formatDuration(d.duration_ms)}` : ""}
        {d.interviewer_name ? ` · with ${d.interviewer_name}` : ""}
      </p>

      <FeedbackForm id={id} detail={d} owner={owner} />

      {d.has_recording && (
        <SavedRecording
          queryKey={["shared-recording", id]}
          fetchLink={() => api.sharedRecordingUrl(id)}
          label={`Listen to ${owner}'s interview`}
        />
      )}

      <section className="mt-8">
        {d.report ? (
          <FeedbackPanel data={d.report} />
        ) : (
          <p className="rounded-lg border bg-muted/40 p-4 text-sm text-muted-foreground">
            {owner} has not created an AI report for this interview.
          </p>
        )}
      </section>

      <Transcript lines={d.transcript} candidate={owner} interviewer={d.interviewer_name ?? "Interviewer"} />
    </Page>
  );
}

function FeedbackForm({ id, detail, owner }: { id: string; detail: SharedDetail; owner: string }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const r = detail.request;
  const [editing, setEditing] = useState(r.status === "open");
  const [rating, setRating] = useState<number | null>(r.rating);
  const [text, setText] = useState(r.feedback ?? "");
  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["shared"] });
  const send = useMutation({
    mutationFn: () => api.giveFeedback(id, rating ?? 0, text.trim()),
    onSuccess: () => {
      refresh();
      setEditing(false);
    },
  });
  const decline = useMutation({
    mutationFn: () => api.declineRequest(id),
    onSuccess: () => {
      refresh();
      router.push("/shared");
    },
  });
  const length = text.trim().length;
  const error = send.error ?? decline.error;

  return (
    <section className="mt-6 space-y-3 rounded-lg border bg-card p-4 text-sm">
      <h2 className="font-medium">Your feedback for {owner}</h2>
      {!editing ? (
        <>
          {r.rating && <Stars value={r.rating} />}
          <p className="whitespace-pre-wrap">{r.feedback}</p>
          <p className="text-xs text-muted-foreground">
            Sent {r.answered_at && formatDate(r.answered_at)}
            {r.edited_at && ` · edited ${formatDate(r.edited_at)}`}
          </p>
          <Button size="sm" variant="outline" onClick={() => setEditing(true)}>
            Edit
          </Button>
        </>
      ) : (
        <>
          <StarPicker value={rating} onChange={setRating} disabled={send.isPending} />
          <p className="text-xs text-muted-foreground">
            What went well, what to change, how it would land with this company. Only {owner} sees it.
          </p>
          <textarea
            aria-label="Your feedback"
            value={text}
            onChange={(e) => setText(e.target.value)}
            maxLength={MAX}
            rows={6}
            className="w-full rounded border bg-background px-3 py-2"
          />
          <div className="flex flex-wrap items-center gap-3">
            <Button size="sm" disabled={send.isPending || !rating || length < MIN} onClick={() => send.mutate()}>
              {send.isPending ? "Sending…" : r.status === "open" ? "Send feedback" : "Save changes"}
            </Button>
            {r.status === "open" ? (
              <Button
                size="sm"
                variant="ghost"
                disabled={decline.isPending}
                onClick={() =>
                  window.confirm(`Decline? ${owner} is told, and you can no longer see this interview.`) &&
                  decline.mutate()
                }
              >
                Decline
              </Button>
            ) : (
              <Button size="sm" variant="ghost" onClick={() => setEditing(false)}>
                Cancel
              </Button>
            )}
            <span className="text-xs text-muted-foreground">
              {!rating
                ? "Pick a rating"
                : length < MIN
                  ? `At least ${MIN} characters`
                  : `${length} / ${MAX}`}
            </span>
          </div>
        </>
      )}
      {error && (
        <p className="text-destructive">
          {error instanceof ApiError && error.status === 404
            ? "This interview is no longer shared with you."
            : (error as Error).message}
        </p>
      )}
    </section>
  );
}

function Page({ children }: { children: React.ReactNode }) {
  return (
    <div className="mx-auto max-w-3xl px-6 py-10">
      <Link href="/shared" className="text-sm text-muted-foreground hover:text-foreground">
        ← Feedback
      </Link>
      <div className="mt-4">{children}</div>
    </div>
  );
}
