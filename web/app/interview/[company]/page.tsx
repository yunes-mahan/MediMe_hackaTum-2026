"use client";

import Link from "next/link";
import { use } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { seniorityLabel } from "@/lib/seniority";
import { AddRoleCard } from "@/components/catalog/missing";
import { PickCard, pickGridClass } from "@/components/catalog/pick-card";

export default function InterviewRolesPage({
  params,
}: {
  params: Promise<{ company: string }>;
}) {
  const { company } = use(params);
  const companyName = decodeURIComponent(company);

  const { data, isLoading, error } = useQuery({
    queryKey: ["roles", companyName],
    queryFn: () => api.listRoles(companyName),
  });

  return (
    <div className="mx-auto max-w-4xl px-6 py-10">
      <nav className="mb-4 text-sm text-muted-foreground">
        <Link href="/interview" className="hover:text-foreground">
          Companies
        </Link>{" "}
        &rsaquo; <span className="text-foreground">{companyName}</span>
      </nav>

      <h1 className="text-2xl font-bold tracking-tight">{companyName}</h1>
      <p className="mt-2 text-muted-foreground">Pick a role to interview for.</p>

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
          <AddRoleCard company={companyName} next="interview" />
          {data.map((r) => (
            <PickCard
              key={r.id}
              href={`/interview/${encodeURIComponent(companyName)}/${encodeURIComponent(r.id)}`}
              title={r.title}
              subtitle={r.seniority ? seniorityLabel(r.seniority) : null}
            />
          ))}
        </div>
      )}
    </div>
  );
}