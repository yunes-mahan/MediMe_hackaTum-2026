"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type ActivityEntry } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Choice, Field } from "@/components/contribute/fields";
import { errorText, Pill } from "@/components/admin/shared";
import { formatDateTime } from "@/lib/format";

const ACTIONS = [
  { value: "question", label: "Questions" },
  { value: "company", label: "Companies" },
  { value: "role", label: "Roles" },
  { value: "interviewer", label: "Interviewers" },
  { value: "tip", label: "Good to know" },
  { value: "video", label: "Videos" },
  { value: "account", label: "Accounts and permissions" },
];

const VERB: Record<string, string> = {
  edit: "edited",
  delete: "deleted",
  follow_up: "made a follow-up of another question:",
  all_roles: "made for all roles:",
  add: "added",
  remove: "removed",
  poster: "replaced the preview of",
  invite: "invited",
  disable: "disabled",
  enable: "enabled",
  permissions: "changed the permissions of",
};

const KIND: Record<string, string> = {
  question: "question", company: "company", role: "role", interviewer: "interviewer",
  tip: "Good to know entry", video: "video", account: "",
};

function describe(e: ActivityEntry): string {
  const [, verb] = e.action.split(".");
  const kind = KIND[e.item_kind] ?? e.item_kind;
  return `${VERB[verb] ?? verb} ${kind}${kind ? " " : ""}${e.item_label ? `"${e.item_label}"` : e.item_id}`;
}

/** Field changes as "type: technical → case"; permissions as before → after. */
function Changes({ changes }: { changes: ActivityEntry["changes"] }) {
  if (!changes) return null;
  const lines = Object.entries(changes).map(([field, value]) =>
    Array.isArray(value) && value.length === 2
      ? `${field}: ${JSON.stringify(value[0])} → ${JSON.stringify(value[1])}`
      : `${field}: ${JSON.stringify(value)}`,
  );
  return (
    <ul className="mt-1 space-y-0.5 break-all font-mono text-xs text-muted-foreground">
      {lines.map((line) => (
        <li key={line}>{line}</li>
      ))}
    </ul>
  );
}

/** Who did what in the admin area; for accounts with Manage accounts. Kept a year. */
export default function AdminActivityPage() {
  const [actor, setActor] = useState<string | null>(null);
  const [company, setCompany] = useState<string | null>(null);
  const [action, setAction] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: api.listAccounts });
  const companies = useQuery({ queryKey: ["companies"], queryFn: api.listCompanies });
  const entries = useQuery({
    queryKey: ["activity", actor, company, action, page],
    queryFn: () =>
      api.activity({ actor_id: actor ?? undefined, company: company ?? undefined, action: action ?? undefined, page }),
  });
  const filter = (set: (v: string | null) => void) => (v: string | null) => {
    set(v);
    setPage(1);
  };
  const data = entries.data;
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <div className="space-y-4">
      <p className="text-sm text-muted-foreground">
        Every change in the admin area, newest first. Kept for one year.
      </p>
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label="Person">
          {(id) => (
            <Choice
              id={id}
              value={actor}
              onChange={filter(setActor)}
              options={(accounts.data ?? []).map((a) => ({ value: a.id, label: a.name ?? a.email ?? a.id }))}
              placeholder="Everyone"
              emptyLabel="Everyone"
            />
          )}
        </Field>
        <Field label="Company">
          {(id) => (
            <Choice
              id={id}
              value={company}
              onChange={filter(setCompany)}
              options={(companies.data ?? []).map((c) => ({ value: c.name, label: c.name }))}
              placeholder="All"
              emptyLabel="All"
            />
          )}
        </Field>
        <Field label="What">
          {(id) => (
            <Choice id={id} value={action} onChange={filter(setAction)} options={ACTIONS} placeholder="Everything" emptyLabel="Everything" />
          )}
        </Field>
      </div>
      {entries.error && <p className="text-sm text-destructive">{errorText(entries.error)}</p>}
      {entries.isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      {data?.items.length === 0 && <p className="text-sm text-muted-foreground">Nothing recorded yet.</p>}
      {!!data?.items.length && (
        <ul className="divide-y rounded-lg border">
          {data.items.map((e) => (
            <li key={e.id} className="p-3 text-sm">
              <p>
                <span className="font-medium">{e.actor_name}</span> {describe(e)}
              </p>
              <div className="mt-1 flex flex-wrap gap-1.5 text-muted-foreground">
                <Pill>{formatDateTime(e.at)}</Pill>
                {e.company && <Pill>{e.company}</Pill>}
              </div>
              <Changes changes={e.changes} />
            </li>
          ))}
        </ul>
      )}
      {pages > 1 && (
        <div className="flex items-center gap-3 text-sm">
          <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
            Newer
          </Button>
          <span className="text-muted-foreground">
            Page {page} of {pages}
          </span>
          <Button size="sm" variant="outline" disabled={page >= pages} onClick={() => setPage((p) => p + 1)}>
            Older
          </Button>
        </div>
      )}
    </div>
  );
}
