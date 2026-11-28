"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type PeerRequest } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { formatDate } from "@/lib/format";
import { Stars } from "@/components/peer/stars";

const STATE: Record<PeerRequest["status"], string> = {
  open: "Waiting",
  answered: "Answered",
  declined: "Declined",
};

/** The owner's view: who was asked, their answers, and withdrawing a request. */
export function PeerRequests({ sessionId }: { sessionId: string }) {
  const requests = useQuery({
    queryKey: ["peer-requests", sessionId],
    queryFn: () => api.feedbackRequests(sessionId),
  });
  if (!requests.data?.length) return null;

  return (
    <section id="feedback" className="mt-8 space-y-3">
      <h2 className="text-lg font-semibold">Feedback from colleagues</h2>
      <ul className="space-y-3">
        {requests.data.map((r) => (
          <RequestRow key={r.id} sessionId={sessionId} request={r} />
        ))}
      </ul>
    </section>
  );
}

function RequestRow({ sessionId, request: r }: { sessionId: string; request: PeerRequest }) {
  const queryClient = useQueryClient();
  const withdraw = useMutation({
    mutationFn: () => api.withdrawRequest(sessionId, r.id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["peer-requests", sessionId] }),
  });
  const name = r.reviewer_name ?? "A former colleague";
  const confirmText =
    r.status === "answered"
      ? `Withdraw ${name}'s access? Their feedback is deleted too.`
      : `Withdraw the request to ${name}? They can no longer see this interview.`;

  return (
    <li className="rounded-lg border p-4 text-sm">
      <div className="flex flex-wrap items-center gap-3">
        <span className="font-medium">{name}</span>
        <span className="rounded-full border px-2 py-0.5 text-xs text-muted-foreground">{STATE[r.status]}</span>
        {r.rating && <Stars value={r.rating} />}
        <span className="text-xs text-muted-foreground">
          {r.answered_at ? `answered ${formatDate(r.answered_at)}` : `asked ${formatDate(r.created_at)}`}
          {r.edited_at && ` · edited ${formatDate(r.edited_at)}`}
        </span>
        {r.status !== "declined" && (
          <Button
            size="sm"
            variant="ghost"
            className="ml-auto"
            disabled={withdraw.isPending}
            onClick={() => window.confirm(confirmText) && withdraw.mutate()}
          >
            Withdraw
          </Button>
        )}
      </div>
      {r.feedback && <p className="mt-2 whitespace-pre-wrap">{r.feedback}</p>}
      {withdraw.error && <p className="mt-2 text-destructive">{(withdraw.error as Error).message}</p>}
    </li>
  );
}
