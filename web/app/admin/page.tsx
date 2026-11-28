"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { api, QUESTION_TYPES, type QuestionType } from "@/lib/api";

const SOURCE_LABEL: Record<string, string> = {
  real_interview: "Real interview",
  contributed: "Contributed",
  web: "From the web",
};

export default function AdminOverviewPage() {
  const overview = useQuery({ queryKey: ["knowledge", "overview"], queryFn: api.knowledgeOverview });
  if (overview.error) return <p className="text-sm text-destructive">{(overview.error as Error).message}</p>;
  const o = overview.data;
  if (!o) return <p className="text-sm text-muted-foreground">Loading…</p>;

  const totals = [
    { label: "Industries", value: o.industries, href: "/admin/companies" },
    { label: "Companies", value: o.companies, href: "/admin/companies" },
    { label: "Roles", value: o.roles, href: "/admin/companies" },
    { label: "Interviewers", value: o.interviewers, href: "/admin/interviewers" },
    { label: "Questions", value: o.questions, href: "/admin/questions" },
  ];

  return (
    <div className="space-y-8">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {totals.map((t) => (
          <Link key={t.label} href={t.href} className="rounded-lg border bg-card p-4 transition-colors hover:bg-accent">
            <p className="text-2xl font-semibold tabular-nums">{t.value}</p>
            <p className="text-sm text-muted-foreground">{t.label}</p>
          </Link>
        ))}
      </div>
      <div className="grid gap-6 sm:grid-cols-2">
        <Breakdown
          title="Questions by source"
          rows={Object.entries(o.questions_by_source).map(([k, v]) => [SOURCE_LABEL[k] ?? k, v, `/admin/questions?source=${k}`])}
          total={o.questions}
        />
        <Breakdown
          title="Questions by type"
          rows={Object.entries(o.questions_by_type).map(([k, v]) => [
            QUESTION_TYPES[k as QuestionType] ?? "Not set",
            v,
            `/admin/questions?type=${k}`,
          ])}
          total={o.questions}
        />
      </div>
    </div>
  );
}

function Breakdown({ title, rows, total }: { title: string; rows: [string, number, string][]; total: number }) {
  return (
    <section className="rounded-lg border bg-card p-4">
      <h2 className="font-semibold">{title}</h2>
      <ul className="mt-3 space-y-2 text-sm">
        {rows.map(([label, value, href]) => (
          <li key={label}>
            <Link href={href} className="flex items-center gap-3 hover:underline">
              <span className="w-36 shrink-0">{label}</span>
              <span className="h-2 flex-1 overflow-hidden rounded bg-muted">
                <span className="block h-full bg-primary" style={{ width: `${total ? (value / total) * 100 : 0}%` }} />
              </span>
              <span className="w-10 text-right tabular-nums">{value}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
