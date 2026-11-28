"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type HistoryItem, type RetentionDays } from "@/lib/api";
import { Choice } from "@/components/contribute/fields";
import { formatDate, formatDuration } from "@/lib/format";

const KEEP_OPTIONS = [
  { value: "30", label: "30 days" },
  { value: "90", label: "90 days" },
  { value: "forever", label: "Until I delete them" },
];

const toValue = (days: RetentionDays) => (days === null ? "forever" : String(days));
const toDays = (value: string | null): RetentionDays =>
  value === "forever" ? null : value === "90" ? 90 : 30;

export default function HistoryPage() {
  const history = useQuery({ queryKey: ["history"], queryFn: api.listHistory });

  return (
    <div className="mx-auto max-w-4xl px-6 py-10">
      <h1 className="text-2xl font-bold tracking-tight">History</h1>
      <p className="mt-2 text-muted-foreground">Your past interviews. Only you can see them, unless you ask a colleague for feedback.</p>

      <KeepTime />

      <section className="mt-8">
        {history.isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
        {history.error && <p className="text-sm text-destructive">{(history.error as Error).message}</p>}
        {history.data?.length === 0 && (
          <p className="text-sm text-muted-foreground">
            No interviews yet.{" "}
            <Link href="/interview" className="underline">
              Start one
            </Link>
          </p>
        )}
        <ul className="divide-y rounded-lg border">
          {history.data?.map((item) => (
            <HistoryRow key={item.id} item={item} />
          ))}
        </ul>
      </section>
    </div>
  );
}

function HistoryRow({ item }: { item: HistoryItem }) {
  return (
    <li>
      <Link
        href={`/history/${encodeURIComponent(item.id)}`}
        className="flex flex-wrap items-center gap-x-4 gap-y-1 p-3 text-sm transition-colors hover:bg-accent"
      >
        <span className="w-28 shrink-0 text-muted-foreground">{formatDate(item.started_at)}</span>
        <span className="min-w-0 flex-1 font-medium">
          {[item.company_name, item.role_title].filter(Boolean).join(" · ") || "Interview"}
        </span>
        <span className="text-muted-foreground tabular-nums">{formatDuration(item.duration_ms)}</span>
        <span className="flex gap-2 text-xs">
          {item.has_report && <span className="rounded-full border px-2 py-0.5">Report</span>}
          {item.has_recording && <span className="rounded-full border px-2 py-0.5">Recording</span>}
        </span>
        <span className="w-full text-xs text-muted-foreground sm:w-auto">
          {item.expires_at ? `Deleted on ${formatDate(item.expires_at)}` : "Kept until you delete it"}
        </span>
      </Link>
    </li>
  );
}

function KeepTime() {
  const queryClient = useQueryClient();
  const settings = useQuery({ queryKey: ["settings"], queryFn: api.getSettings });
  const change = useMutation({
    mutationFn: (days: RetentionDays) => api.setRetention(days),
    onSuccess: (data) => {
      queryClient.setQueryData(["settings"], data);
      // Interviews past the new keep time disappear right away.
      void queryClient.invalidateQueries({ queryKey: ["history"] });
    },
  });
  if (!settings.data) return null;

  return (
    <div className="mt-6 flex flex-wrap items-end gap-4 rounded-lg border bg-card p-4 text-sm">
      <div className="w-56">
        <label htmlFor="keep-time" className="font-medium">
          Keep my interviews
        </label>
        <Choice
          id="keep-time"
          value={toValue(settings.data.retention_days)}
          onChange={(v) => change.mutate(toDays(v))}
          options={KEEP_OPTIONS}
          placeholder="Keep time"
          disabled={change.isPending}
        />
      </div>
      <p className="max-w-md text-xs text-muted-foreground">
        Counted from each interview&apos;s date and applies to all your interviews, including existing ones. Older
        interviews are deleted with their report, transcript and recording.
      </p>
      {change.error && <p className="text-xs text-destructive">{(change.error as Error).message}</p>}
    </div>
  );
}
