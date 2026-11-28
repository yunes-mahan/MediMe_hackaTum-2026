"use client";

import { use } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { FeedbackPanel } from "@/components/interview/feedback-panel";
import { SavedRecording, Transcript } from "@/components/history/interview-parts";
import { AskColleague } from "@/components/peer/ask-colleague";
import { PeerRequests } from "@/components/peer/peer-requests";
import { formatDate, formatDuration } from "@/lib/format";

export default function HistoryItemPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const router = useRouter();
  const queryClient = useQueryClient();
  const detail = useQuery({ queryKey: ["history", id], queryFn: () => api.getHistoryItem(id) });

  const report = useMutation({
    mutationFn: () => api.createInterviewFeedback(id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["history"] }),
  });
  const remove = useMutation({
    mutationFn: () => api.deleteHistoryItem(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["history"] });
      router.push("/history");
    },
  });

  if (detail.isLoading) return <Page><p className="text-sm text-muted-foreground">Loading…</p></Page>;
  if (!detail.data) {
    return (
      <Page>
        <p className="text-sm text-muted-foreground">This interview does not exist or was deleted.</p>
      </Page>
    );
  }
  const d = detail.data;
  const confirmDelete = () => {
    if (
      window.confirm(
        "Delete this interview with its report, transcript and recording? It disappears right away; a recording stays technically restorable for 7 days, then it is gone for good.",
      )
    ) {
      remove.mutate();
    }
  };

  return (
    <Page>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            {[d.company_name, d.role_title].filter(Boolean).join(" · ") || "Interview"}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {formatDate(d.started_at)}
            {d.duration_ms ? ` · ${formatDuration(d.duration_ms)}` : ""}
            {d.interviewer_name ? ` · with ${d.interviewer_name}` : ""}
            {d.expires_at ? ` · deleted on ${formatDate(d.expires_at)}` : ""}
          </p>
        </div>
        <Button variant="outline" size="sm" disabled={remove.isPending} onClick={confirmDelete}>
          {remove.isPending ? "Deleting…" : "Delete interview"}
        </Button>
      </div>
      {remove.error && <p className="mt-2 text-sm text-destructive">{(remove.error as Error).message}</p>}

      {d.has_recording && (
        <SavedRecording
          queryKey={["recording", id]}
          fetchLink={() => api.recordingViewUrl(id)}
          label="Listen to your interview"
        />
      )}

      <section className="mt-8">
        {d.report || report.data ? (
          <FeedbackPanel data={(d.report ?? report.data)!} />
        ) : (
          <div className="flex flex-wrap items-center gap-3 rounded-lg border bg-muted/40 p-4 text-sm">
            <span>No report for this interview yet.</span>
            <Button onClick={() => report.mutate()} disabled={report.isPending}>
              {report.isPending ? "Analyzing your interview…" : "Get report"}
            </Button>
            {report.error && <span className="text-destructive">{(report.error as Error).message}</span>}
          </div>
        )}
      </section>

      <Transcript lines={d.transcript} candidate="You" interviewer={d.interviewer_name ?? "Interviewer"} />

      <PeerRequests sessionId={id} />
      <div className="mt-6">
        <AskColleague sessionId={id} />
      </div>
    </Page>
  );
}

function Page({ children }: { children: React.ReactNode }) {
  return (
    <div className="mx-auto max-w-3xl px-6 py-10">
      <Link href="/history" className="text-sm text-muted-foreground hover:text-foreground">
        ← History
      </Link>
      <div className="mt-4">{children}</div>
    </div>
  );
}
