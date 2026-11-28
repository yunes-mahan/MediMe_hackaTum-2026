"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Network, Pencil, Plus, Trash2 } from "lucide-react";
import { api, type CaseSummary } from "@/lib/api";
import { can } from "@/lib/permissions";
import { buttonVariants, Button } from "@/components/ui/button";
import { errorText } from "@/components/auth/auth-form";
import { PatientAvatar } from "@/components/cases/patient-avatar";

/** Admin: every patient case, drafts included; edit, see the graph or delete. */
export default function AdminCasesPage() {
  const cases = useQuery({ queryKey: ["admin-cases"], queryFn: api.adminCases });
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: 60_000 });
  const mayDelete = can(me.data, "knowledge.delete");
  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Patients</h1>
          <p className="mt-2 text-muted-foreground">
            Edit a patient&rsquo;s story, file, personality and how they are played, see its graph, or remove it.
          </p>
        </div>
        <Link href="/cases/add" className={buttonVariants({ variant: "outline" })}>
          <Plus aria-hidden className="size-4" />
          Add a patient
        </Link>
      </div>
      {cases.error && <p className="mt-4 text-sm text-destructive">{errorText(cases.error)}</p>}
      <ul className="mt-6 divide-y overflow-hidden rounded-2xl border bg-card">
        {cases.data?.map((c) => (
          <Row key={c.id} c={c} mayDelete={mayDelete} />
        ))}
      </ul>
      {cases.data?.length === 0 && <p className="mt-4 text-sm text-muted-foreground">No patients yet.</p>}
    </div>
  );
}

function Row({ c, mayDelete }: { c: CaseSummary; mayDelete: boolean }) {
  const queryClient = useQueryClient();
  const remove = useMutation({
    mutationFn: () => api.deleteCase(c.id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["admin-cases"] });
      void queryClient.invalidateQueries({ queryKey: ["cases"] });
    },
  });
  return (
    <li className="flex flex-wrap items-center gap-3 p-3 text-sm">
      <PatientAvatar caseId={c.id} name={c.patient_name} size="sm" />
      <Link href={`/admin/cases/${c.id}`} className="min-w-48 flex-1 hover:text-primary">
        <span className="block font-medium">{c.title}</span>
        <span className="text-xs text-muted-foreground">
          {c.patient_name}, {c.patient_age} · {c.specialty.name_en}
        </span>
      </Link>
      <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${c.status === "published" ? "bg-success-soft text-success" : "bg-warning-soft text-warning"}`}>
        {c.status === "published" ? "Published" : "Draft"}
      </span>
      <span className="flex gap-1">
        <Link href={`/admin/cases/${c.id}`} className={buttonVariants({ variant: "ghost", size: "icon-sm" })} aria-label={`Edit ${c.title}`} title="Edit">
          <Pencil className="size-4" />
        </Link>
        <Link
          href={`/admin/graph?case=${encodeURIComponent(c.id)}`}
          className={buttonVariants({ variant: "ghost", size: "icon-sm" })}
          aria-label={`Graph of ${c.title}`}
          title="Graph"
        >
          <Network className="size-4" />
        </Link>
        {mayDelete && (
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={`Delete ${c.title}`}
            title="Delete"
            disabled={remove.isPending}
            onClick={() =>
              window.confirm(`Delete "${c.title}" (${c.patient_name})? Students no longer see it. Past conversations keep their feedback.`) &&
              remove.mutate()
            }
          >
            <Trash2 className="size-4 text-destructive" />
          </Button>
        )}
      </span>
      {remove.error && <p className="w-full text-destructive">{errorText(remove.error)}</p>}
    </li>
  );
}
