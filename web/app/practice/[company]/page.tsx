"use client";

import Link from "next/link";
import { use } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { seniorityLabel } from "@/lib/seniority";
import { AddRoleCard } from "@/components/catalog/missing";
import { PickCard, pickGridClass } from "@/components/catalog/pick-card";

type Params = { company: string };

export default function PracticePickRolePage({
  params,
}: {
  params: Promise<Params>;
}) {
  const { company } = use(params);
  const companyName = decodeURIComponent(company);

  const { data, isLoading, error } = useQuery({
    queryKey: ["roles", companyName],
    queryFn: () => api.listRoles(companyName),
  });

  return (
    <div className="mx-auto max-w-6xl px-6 py-10">
      <nav className="mb-4 text-sm text-muted-foreground">
        <Link href="/practice" className="hover:text-foreground">
          Companies
        </Link>
        <span className="mx-2">/</span>
        <span className="text-foreground">{companyName}</span>
      </nav>

      <h1 className="text-2xl font-bold tracking-tight">
        Pick a role at {companyName}
      </h1>

      {isLoading && (
        <p className="mt-6 text-sm text-muted-foreground">Loading…</p>
      )}
      {error && (
        <p className="mt-6 text-sm text-destructive">
          Error: {(error as Error).message}
        </p>
      )}

      {data && (
        <div className={`mt-6 ${pickGridClass} sm:grid-cols-2`}>
          <AddRoleCard company={companyName} next="practice" />
          {data.map((r) => (
            <PickCard
              key={r.id}
              href={`/practice/${encodeURIComponent(companyName)}/${encodeURIComponent(r.id)}`}
              title={r.title}
              subtitle={[seniorityLabel(r.seniority), r.description].filter(Boolean).join(" · ")}
            />
          ))}
        </div>
      )}
    </div>
  );
}
