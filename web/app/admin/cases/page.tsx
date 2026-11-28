"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { patientLine } from "@/lib/cases";

/** Admin: every patient case, drafts included. */
export default function AdminCasesPage() {
  const cases = useQuery({ queryKey: ["admin-cases"], queryFn: api.adminCases });
  return (
    <div>
      <h1 className="text-2xl font-bold tracking-tight">Patients</h1>
      <p className="mt-2 text-muted-foreground">
        How each patient is played: voice, speed, how much they tell, opening line, time and extra instructions.
      </p>
      {cases.error && <p className="mt-4 text-sm text-destructive">{(cases.error as Error).message}</p>}
      <ul className="mt-6 divide-y rounded-lg border">
        {cases.data?.map((c) => (
          <li key={c.id}>
            <Link href={`/admin/cases/${c.id}`} className="flex flex-wrap items-center gap-x-4 gap-y-1 p-3 text-sm hover:bg-muted/50">
              <span className="min-w-48 flex-1 font-medium">{c.title}</span>
              <span className="text-muted-foreground">{patientLine(c)}</span>
              <span className="text-muted-foreground">{c.specialty.name_en}</span>
              <span className={c.status === "published" ? "text-emerald-700 dark:text-emerald-400" : "text-amber-700 dark:text-amber-300"}>
                {c.status === "published" ? "Published" : "Draft"}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
