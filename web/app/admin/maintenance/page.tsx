"use client";

import { useQuery } from "@tanstack/react-query";
import { api, type CleanupRun } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";

const SOURCE: Record<CleanupRun["source"], string> = { job: "Script", api: "App" };

function result(run: CleanupRun): string {
  if (run.status === "failed") return run.error ?? "Failed";
  const parts = [
    run.expired_sessions && `${run.expired_sessions} expired conversations`,
    run.orphaned_recordings && `${run.orphaned_recordings} unfinished uploads`,
    run.old_notifications && `${run.old_notifications} old notifications`,
  ].filter(Boolean);
  return parts.length ? `Deleted ${parts.join(", ")}` : "Nothing to delete";
}

const NOTICE = "rounded-lg border p-4 text-sm";
const GOOD = "border-emerald-300 bg-emerald-50 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-200";
const BAD = "border-destructive/50 bg-destructive/10 text-destructive";

/** Data cleanup: conversations past their keep time, unfinished uploads, old notifications. */
function CleanupSection() {
  const status = useQuery({ queryKey: ["admin", "cleanup"], queryFn: api.cleanupStatus });
  if (status.error) return <p className="text-sm text-destructive">{(status.error as Error).message}</p>;
  const s = status.data;
  if (!s) return <p className="text-sm text-muted-foreground">Loading…</p>;
  const last = s.runs[0];

  return (
    <div className="space-y-6">
      <section className="space-y-1">
        <h2 className="text-lg font-semibold">Data cleanup</h2>
        <p className="text-sm text-muted-foreground">
          Deletes conversations past their keep time with their shares, unfinished video uploads and
          notifications older than 90 days. Runs when the API starts and every 6 hours while it is running. Runs
          are kept here for 90 days.
        </p>
      </section>

      <div
        role="status"
        className={cn(NOTICE, s.overdue ? BAD : GOOD)}
      >
        {s.overdue ? (
          <p>
            <span className="font-medium">No successful cleanup in the last 2 days.</span>{" "}
            {s.last_success_at ? `Last one: ${formatDateTime(s.last_success_at)}.` : "None recorded yet."} It runs only
            while the API is running; if it was, check the API log.
          </p>
        ) : (
          <p>
            <span className="font-medium">Cleanup is running.</span> Last successful run:{" "}
            {s.last_success_at && formatDateTime(s.last_success_at)}.
          </p>
        )}
        {last?.status === "failed" && <p className="mt-1">The latest run failed: {last.error}</p>}
      </div>

      {s.runs.length === 0 ? (
        <p className="text-sm text-muted-foreground">No runs recorded yet.</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border">
          <table className="w-full text-sm">
            <caption className="sr-only">Last {s.runs.length} cleanup runs, newest first</caption>
            <thead className="bg-muted/50 text-left text-xs text-muted-foreground">
              <tr>
                <th scope="col" className="px-3 py-2 font-medium">When</th>
                <th scope="col" className="px-3 py-2 font-medium">From</th>
                <th scope="col" className="px-3 py-2 font-medium">Result</th>
                <th scope="col" className="px-3 py-2 text-right font-medium">Took</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {s.runs.map((run) => (
                <tr key={run.id} className={run.status === "failed" ? "text-destructive" : undefined}>
                  <td className="whitespace-nowrap px-3 py-2">{formatDateTime(run.started_at)}</td>
                  <td className="whitespace-nowrap px-3 py-2">{SOURCE[run.source]}</td>
                  <td className="px-3 py-2">{result(run)}</td>
                  <td className="whitespace-nowrap px-3 py-2 text-right tabular-nums">
                    {(run.duration_ms / 1000).toFixed(1)} s
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default function MaintenancePage() {
  return (
    <div className="space-y-10">
      <CleanupSection />
    </div>
  );
}
