"use client";

import { useQuery } from "@tanstack/react-query";
import { api, type CleanupRun } from "@/lib/api";
import { formatDate, formatDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";

const SOURCE: Record<CleanupRun["source"], string> = { job: "Nightly job", api: "App" };

function result(run: CleanupRun): string {
  if (run.status === "failed") return run.error ?? "Failed";
  const parts = [
    run.expired_sessions && `${run.expired_sessions} expired interviews`,
    run.deleted_recordings && `${run.deleted_recordings} recordings`,
    run.orphaned_recordings && `${run.orphaned_recordings} unfinished uploads`,
    run.old_notifications && `${run.old_notifications} old notifications`,
  ].filter(Boolean);
  return parts.length ? `Deleted ${parts.join(", ")}` : "Nothing to delete";
}

const NOTICE = "rounded-lg border p-4 text-sm";
const GOOD = "border-emerald-300 bg-emerald-50 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-200";
const WARN = "border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200";
const BAD = "border-destructive/50 bg-destructive/10 text-destructive";

/** Steps an admin follows once a year, when Key Vault has renewed the certificate. */
function UploadSteps() {
  return (
    <ol className="mt-2 list-decimal space-y-1 pl-5">
      <li>
        Download the public certificate: <code>az keyvault certificate download --vault-name &lt;vault&gt; -n
        graph-api-cert -f graph-api-cert.cer -e DER</code>
      </li>
      <li>
        In the Entra admin center, switch to the sign-in tenant, open App registrations, then Interview Prep API, then
        Certificates &amp; secrets, and upload the file.
      </li>
      <li>Reload this page. The new thumbprint should show as in use.</li>
    </ol>
  );
}

/** Invitations and account changes need the API to sign in to Microsoft Graph with a Key Vault certificate. */
function GraphCertificateCard() {
  const cert = useQuery({ queryKey: ["admin", "graph-certificate"], queryFn: api.graphCertificateStatus });
  const c = cert.data;

  return (
    <section className="space-y-2">
      <h2 className="text-lg font-semibold">Invitation certificate</h2>
      <p className="text-sm text-muted-foreground">
        The app signs in to the account service with a certificate stored in Key Vault. Key Vault renews it 30 days
        before it expires; the renewed one must then be uploaded to the app registration once.
      </p>
      {cert.error ? (
        <p className="text-sm text-destructive">{(cert.error as Error).message}</p>
      ) : !c ? (
        <p className="text-sm text-muted-foreground">Checking…</p>
      ) : !c.ok ? (
        <div role="status" className={cn(NOTICE, BAD)}>
          <p>
            <span className="font-medium">Invitations do not work.</span> {c.error}
          </p>
        </div>
      ) : (
        <div role="status" className={cn(NOTICE, c.warning ? WARN : GOOD)}>
          <p>
            <span className="font-medium">
              Valid until {c.expires_on ? formatDate(c.expires_on) : "unknown"}.
            </span>{" "}
            Thumbprint <code className="break-all">{c.thumbprint}</code>
          </p>
          {c.warning && (
            <>
              <p className="mt-2 font-medium">{c.warning}</p>
              {c.renewal_waiting && <UploadSteps />}
            </>
          )}
        </div>
      )}
    </section>
  );
}

/** Data cleanup: interviews past their keep time, their recordings, unfinished uploads, old notifications. */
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
          Deletes interviews past their keep time with their recordings and feedback, unfinished uploads and
          notifications older than 90 days. Runs every night at 03:00 (04:00 in summer) and every 6 hours while
          the app is in use. Runs are kept here for 90 days.
        </p>
      </section>

      <div
        role="status"
        className={cn(NOTICE, s.overdue ? BAD : GOOD)}
      >
        {s.overdue ? (
          <p>
            <span className="font-medium">No successful cleanup in the last 2 days.</span>{" "}
            {s.last_success_at ? `Last one: ${formatDateTime(s.last_success_at)}.` : "None recorded yet."} Check the
            cleanup job&apos;s log in Azure.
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
      <GraphCertificateCard />
      <CleanupSection />
    </div>
  );
}
