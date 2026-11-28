"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { api, type ResearchJob } from "@/lib/api";
import { Button } from "@/components/ui/button";

/** Shared query, so other parts of the page (e.g. Continue) can follow the job too. */
export function useResearchJob(jobId: string | null) {
  return useQuery({
    queryKey: ["research-job", jobId],
    queryFn: () => api.getResearchJob(jobId!),
    enabled: Boolean(jobId),
    refetchInterval: (q) => (q.state.data?.status === "running" ? 3000 : false),
  });
}

/** Live status of a background web search: spinner, timer, Stop, then an honest result. */
export function ResearchStatus({ jobId }: { jobId: string }) {
  const queryClient = useQueryClient();
  const job = useResearchJob(jobId);
  const cancel = useMutation({
    mutationFn: () => api.cancelResearch(jobId),
    onSuccess: (data) => queryClient.setQueryData(["research-job", jobId], data),
  });
  const status = job.data?.status;
  const done = status === "done";

  // When questions arrive, lists elsewhere (Practice, Interview) must refresh.
  useEffect(() => {
    if (done) void queryClient.invalidateQueries({ queryKey: ["role-questions"] });
  }, [done, queryClient]);

  return (
    <div className="rounded border bg-background p-3 text-sm" aria-live="polite">
      {(!status || status === "running") && (
        <div className="flex flex-wrap items-center gap-3">
          <Loader2 className="size-4 animate-spin text-primary" aria-hidden />
          <span>
            Searching the web for interview questions
            {job.data && <Elapsed since={job.data.created_at} />}. This usually takes under a
            minute; you can leave this page.
          </span>
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={cancel.isPending || !job.data}
            onClick={() => cancel.mutate()}
          >
            {cancel.isPending ? "Stopping…" : "Stop"}
          </Button>
        </div>
      )}
      {done && job.data && <ResearchResult job={job.data} />}
      {status === "cancelled" && (
        <p className="text-muted-foreground">Web search stopped. Nothing from it was saved.</p>
      )}
      {status === "failed" && <p className="text-destructive">{job.data!.error}</p>}
    </div>
  );
}

function ResearchResult({ job }: { job: ResearchJob }) {
  const skipped = job.found - job.saved - job.merged;
  const reasons = [
    [job.dropped.generic, "generic prep questions, not reported from a real interview"],
    [job.dropped.unverified_source, "without a source we could verify"],
    [job.dropped.other_role, "for a different role or seniority"],
    [job.dropped.low_confidence, "too uncertain"],
  ] as const;
  const known = reasons.filter(([n]) => n > 0);

  return (
    <div className="space-y-1">
      <p>
        <span className="font-medium">Web search finished.</span>{" "}
        {job.pages > 0 && `Looked at ${job.pages} pages. `}
        {job.saved > 0
          ? `${job.saved} new question${job.saved === 1 ? "" : "s"} added, marked as unverified.`
          : "No new questions were added."}
        {job.merged > 0 &&
          ` ${job.merged} matched questions we already had and now count as asked again.`}
      </p>
      {skipped > 0 && (
        <p className="text-muted-foreground">
          {skipped} possible question{skipped === 1 ? " was" : "s were"} skipped
          {known.length > 0
            ? `: ${known.map(([n, why]) => `${n} ${why}`).join(", ")}.`
            : " (generic, unverifiable or for another role)."}
        </p>
      )}
      {job.saved === 0 && job.merged === 0 && (
        <p className="text-muted-foreground">
          Little seems to be published about interviews for this role. Interviews still use
          common questions for the same job at other companies, and you can add questions
          yourself if you have any.
        </p>
      )}
    </div>
  );
}

function Elapsed({ since }: { since: string }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  const seconds = Math.max(0, Math.floor((now - new Date(since).getTime()) / 1000));
  return (
    <span className="tabular-nums">
      {" "}
      ({Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")})
    </span>
  );
}
