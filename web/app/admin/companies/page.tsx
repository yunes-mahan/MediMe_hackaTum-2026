"use client";

import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, SENIORITIES, type AdminCompany, type AdminRole } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { DeleteButton, errorText, InlineEdit, Pill } from "@/components/admin/shared";
import { useCan } from "@/lib/useCan";

export default function AdminCompaniesPage() {
  return (
    <Suspense fallback={null}>
      <Companies />
    </Suspense>
  );
}

function Companies() {
  const companies = useQuery({ queryKey: ["knowledge", "companies"], queryFn: api.adminCompanies });
  const roles = useQuery({ queryKey: ["knowledge", "roles"], queryFn: api.adminRoles });
  const [filter, setFilter] = useState(useSearchParams().get("q") ?? "");

  const shown = (companies.data ?? []).filter((c) =>
    `${c.name} ${c.industry ?? ""}`.toLowerCase().includes(filter.trim().toLowerCase()),
  );

  return (
    <div className="space-y-4">
      <input
        aria-label="Filter companies by name or industry"
        placeholder="Filter by company or industry"
        value={filter}
        onChange={(e) => setFilter(e.target.value)}
        className="w-full max-w-sm rounded border bg-background px-3 py-2 text-sm"
      />
      {(companies.error || roles.error) && <p className="text-sm text-destructive">{errorText(companies.error ?? roles.error)}</p>}
      {companies.isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      <ul className="space-y-3">
        {shown.map((c) => (
          <CompanyCard key={c.name} company={c} roles={(roles.data ?? []).filter((r) => r.company === c.name)} />
        ))}
      </ul>
    </div>
  );
}

function CompanyCard({ company: c, roles }: { company: AdminCompany; roles: AdminRole[] }) {
  const may = useCan();
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["knowledge"] });
  const save = useMutation({
    mutationFn: (changes: Record<string, string | null>) => api.editCompany(c.name, changes),
    onSuccess: () => {
      refresh();
      // Practice and Interview lists use the company name too.
      void queryClient.invalidateQueries({ queryKey: ["companies"] });
      setEditing(false);
    },
  });
  const remove = useMutation({ mutationFn: () => api.deleteKnowledge("companies", c.name), onSuccess: refresh });

  return (
    <li className="rounded-lg border p-4 text-sm">
      <div className="flex flex-wrap items-start gap-3">
        <div className="min-w-0 flex-1">
          <p className="font-medium">{c.name}</p>
          <div className="mt-1 flex flex-wrap gap-1.5 text-muted-foreground">
            {c.industry && <Pill>{c.industry}</Pill>}
            {c.hq && <Pill>{c.hq}</Pill>}
            <Pill>{c.roles} role{c.roles === 1 ? "" : "s"}</Pill>
            <Link href={`/admin/questions?company=${encodeURIComponent(c.name)}`} className="underline-offset-2 hover:underline">
              <Pill>{c.questions} question{c.questions === 1 ? "" : "s"}</Pill>
            </Link>
          </div>
        </div>
        <div className="flex gap-2">
          {may("knowledge.edit", c.name) && (
            <Button size="sm" variant="outline" onClick={() => setEditing((e) => !e)}>
              {editing ? "Close" : "Edit"}
            </Button>
          )}
          {may("knowledge.delete", c.name) && (
            <DeleteButton
              pending={remove.isPending}
              blockedReason={c.roles > 0 ? "Delete or move its roles first" : null}
              confirmText={`Delete ${c.name} and its interviewers? This cannot be undone.`}
              onDelete={() => remove.mutate()}
            />
          )}
        </div>
      </div>
      {remove.error && <p className="mt-2 text-destructive">{errorText(remove.error)}</p>}
      {editing && (
        <InlineEdit
          fields={[
            { key: "name", label: "Name", value: c.name, maxLength: 100, required: true, hint: "Renaming changes the company's address in Practice and Interview." },
            { key: "industry", label: "Industry", value: c.industry, maxLength: 60 },
            { key: "website", label: "Website", value: c.website, maxLength: 200, hint: "Full address, e.g. https://www.airbus.com" },
            { key: "hq", label: "Headquarters", value: c.hq, maxLength: 200 },
          ]}
          pending={save.isPending}
          error={save.error}
          onSave={(changes) => save.mutate(changes)}
          onCancel={() => setEditing(false)}
        />
      )}
      {roles.length > 0 && (
        <ul className="mt-3 divide-y rounded border">
          {roles.map((r) => (
            <RoleRow key={r.id} role={r} />
          ))}
        </ul>
      )}
    </li>
  );
}

function RoleRow({ role: r }: { role: AdminRole }) {
  const may = useCan();
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["knowledge"] });
  const save = useMutation({
    mutationFn: (changes: Record<string, string | null>) => api.editRole(r.id, changes),
    onSuccess: () => {
      refresh();
      setEditing(false);
    },
  });
  const remove = useMutation({ mutationFn: () => api.deleteKnowledge("roles", r.id), onSuccess: refresh });

  return (
    <li className="p-3">
      <div className="flex flex-wrap items-center gap-3">
        <div className="min-w-0 flex-1">
          <span>{r.title}</span>
          {r.seniority && <span className="text-muted-foreground"> · {r.seniority}</span>}
        </div>
        <Link href={`/admin/questions?company=${encodeURIComponent(r.company)}&role_id=${encodeURIComponent(r.id)}`} className="text-muted-foreground hover:underline">
          {r.questions} question{r.questions === 1 ? "" : "s"}
        </Link>
        <span className="text-muted-foreground">
          {r.interviewers} interviewer{r.interviewers === 1 ? "" : "s"}
        </span>
        {may("knowledge.edit", r.company) && (
          <Button size="sm" variant="outline" onClick={() => setEditing((e) => !e)}>
            {editing ? "Close" : "Edit"}
          </Button>
        )}
        {may("knowledge.delete", r.company) && (
          <DeleteButton
            pending={remove.isPending}
            blockedReason={r.questions > 0 ? `This role still has ${r.questions} questions` : null}
            confirmText={`Delete the role ${r.title}? This cannot be undone.`}
            onDelete={() => remove.mutate()}
          />
        )}
      </div>
      {remove.error && <p className="mt-2 text-destructive">{errorText(remove.error)}</p>}
      {editing && (
        <InlineEdit
          fields={[
            { key: "title", label: "Title", value: r.title, maxLength: 100, required: true },
            { key: "seniority", label: "Seniority", value: r.seniority, maxLength: 20, options: SENIORITIES },
            { key: "description", label: "Description", value: r.description, maxLength: 2000, multiline: true },
          ]}
          pending={save.isPending}
          error={save.error}
          onSave={(changes) => save.mutate(changes)}
          onCancel={() => setEditing(false)}
        />
      )}
    </li>
  );
}
