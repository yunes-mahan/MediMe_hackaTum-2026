"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { api, type SharedItem } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { Stars } from "@/components/peer/stars";

export default function SharedPage() {
  const shared = useQuery({ queryKey: ["shared"], queryFn: api.sharedWithMe });
  const waiting = shared.data?.filter((item) => item.request.status === "open") ?? [];
  const answered = shared.data?.filter((item) => item.request.status === "answered") ?? [];

  return (
    <div className="mx-auto max-w-4xl px-6 py-10">
      <h1 className="text-2xl font-bold tracking-tight">Feedback</h1>
      <p className="mt-2 text-muted-foreground">Interviews colleagues asked you to give feedback on.</p>

      {shared.isLoading && <p className="mt-8 text-sm text-muted-foreground">Loading…</p>}
      {shared.error && <p className="mt-8 text-sm text-destructive">{(shared.error as Error).message}</p>}
      {shared.data && (
        <>
          <Section title="Waiting for you" items={waiting} empty="Nothing waiting. You're all caught up." />
          <Section title="You answered" items={answered} empty="You haven't given feedback yet." />
        </>
      )}
    </div>
  );
}

function Section({ title, items, empty }: { title: string; items: SharedItem[]; empty: string }) {
  return (
    <section className="mt-8">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
        {title} {items.length > 0 && `(${items.length})`}
      </h2>
      {items.length === 0 ? (
        <p className="mt-3 text-sm text-muted-foreground">{empty}</p>
      ) : (
        <ul className="mt-3 divide-y rounded-lg border">
          {items.map((item) => (
            <li key={item.session_id}>
              <Link
                href={`/shared/${encodeURIComponent(item.session_id)}`}
                className="flex flex-wrap items-center gap-3 p-4 text-sm hover:bg-muted/50"
              >
                <span className="font-medium">{item.owner_name ?? "A colleague"}</span>
                <span className="text-muted-foreground">
                  {[item.company_name, item.role_title].filter(Boolean).join(" · ") || "Interview"} ·{" "}
                  {formatDate(item.started_at)}
                </span>
                <span className="ml-auto flex items-center gap-3 text-xs text-muted-foreground">
                  {item.request.status === "open" ? (
                    `asked ${formatDate(item.request.created_at)}`
                  ) : (
                    <>
                      {item.request.rating && <Stars value={item.request.rating} />}
                      {item.request.answered_at && `answered ${formatDate(item.request.answered_at)}`}
                    </>
                  )}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
