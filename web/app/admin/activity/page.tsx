"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type ActivityEntry } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Choice, Field } from "@/components/form/fields";
import { errorText, Pill } from "@/components/admin/shared";
import { formatDateTime } from "@/lib/format";

const ACTIONS = [
  { value: "case", label: "Patients" },
  { value: "video", label: "Videos" },
  { value: "account", label: "Accounts and permissions" },
];

const VERB: Record<string, string> = {
  edit: "edited",
  delete: "deleted",
  add: "added",
  remove: "removed",
  poster: "replaced the preview of",
  featured: "showed on the home page:",
  unfeatured: "removed from the home page:",
  invite: "invited",
  disable: "disabled",
  enable: "enabled",
  permissions: "changed the permissions of",
  register: "registered",
  role: "changed the role of",
  password: "set a one-time password for",
  draft: "added the draft",
  simulation: "changed the simulation of",
  persona: "changed the personality of",
  ai_key: "set the",
  ai_key_remove: "removed the",
  media_add: "added a file to",
  media_edit: "edited a file of",
  media_replace: "replaced a file of",
  media_remove: "removed a file from",
  publish: "published",
  unpublish: "set to draft",
};

const KIND: Record<string, string> = { video: "video", account: "", case: "patient", settings: "" };

function describe(e: ActivityEntry): string {
  const [, verb] = e.action.split(".");
  const kind = KIND[e.item_kind] ?? e.item_kind;
  return `${VERB[verb] ?? verb} ${kind}${kind ? " " : ""}${e.item_label ? `"${e.item_label}"` : e.item_id}`;
}

/** Field changes as "voice: alloy → coral"; permissions as before → after. */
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
  const [action, setAction] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: api.listAccounts });
  const entries = useQuery({
    queryKey: ["activity", actor, action, page],
    queryFn: () => api.activity({ actor_id: actor ?? undefined, action: action ?? undefined, page }),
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
      <div className="grid gap-3 sm:grid-cols-2">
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
