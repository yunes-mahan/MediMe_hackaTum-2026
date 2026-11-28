"use client";

import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError, type AppUser, type Grants } from "@/lib/api";
import { can } from "@/lib/permissions";
import { Button } from "@/components/ui/button";
import { Field, TextInput } from "@/components/contribute/fields";
import { PermissionEditor, permissionSummary } from "@/components/admin/permission-editor";

const NO_GRANTS: Grants = { permissions: [], company_permissions: {} };

function useCompanyNames(): string[] {
  const companies = useQuery({ queryKey: ["companies"], queryFn: api.listCompanies });
  return (companies.data ?? []).map((c) => c.name);
}

const STATUS_LABEL: Record<AppUser["status"], string> = {
  invited: "Invited",
  active: "Active",
  disabled: "Disabled",
  removed: "Removed",
};

function errorText(error: unknown): string {
  if (error instanceof ApiError) {
    const detail = (error.body as { detail?: unknown })?.detail;
    if (typeof detail === "string") return detail;
  }
  return error instanceof Error ? error.message : "Something went wrong";
}

function formatDate(value: string | null): string {
  return value ? new Date(value).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "";
}

export default function AdminUsersPage() {
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: 60_000 });
  const accounts = useQuery({
    queryKey: ["accounts"],
    queryFn: api.listAccounts,
    enabled: can(me.data, "accounts.manage"),
  });

  if (me.isLoading) return <Page><p className="text-sm text-muted-foreground">Loading…</p></Page>;
  if (!can(me.data, "accounts.manage")) {
    return (
      <Page>
        <p className="text-sm text-muted-foreground">This page needs the Manage accounts permission.</p>
      </Page>
    );
  }
  return (
    <Page>
      <AddAccount />
      <section className="mt-10">
        <h2 className="text-lg font-semibold">Accounts</h2>
        {accounts.error && <p className="mt-2 text-sm text-destructive">{errorText(accounts.error)}</p>}
        {accounts.isLoading && <p className="mt-2 text-sm text-muted-foreground">Loading…</p>}
        <ul className="mt-3 divide-y rounded-lg border">
          {accounts.data?.map((a) => (
            <AccountRow key={a.id} account={a} isMe={a.id === me.data?.id} />
          ))}
        </ul>
      </section>
    </Page>
  );
}

function Page({ children }: { children: React.ReactNode }) {
  // Inside the admin layout, which provides the page frame and tabs.
  return (
    <div>
      <h1 className="text-2xl font-bold tracking-tight">Accounts</h1>
      <p className="mt-2 text-muted-foreground">
        Only people you add here can sign in. They get an email to set their own password.
      </p>
      <div className="mt-8">{children}</div>
    </div>
  );
}

function AddAccount() {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [grants, setGrants] = useState<Grants>(NO_GRANTS);
  const companies = useCompanyNames();
  const add = useMutation({
    mutationFn: () => api.addAccount({ name: name.trim(), email: email.trim(), ...grants }),
    onSuccess: () => {
      setName("");
      setEmail("");
      setGrants(NO_GRANTS);
      void queryClient.invalidateQueries({ queryKey: ["accounts"] });
    },
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (name.trim() && email.trim()) add.mutate();
  };

  return (
    <form onSubmit={submit} className="space-y-4 rounded-lg border bg-card p-4">
      <h2 className="font-semibold">Add a person</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Name" required>
          {(id, invalid) => (
            <TextInput id={id} invalid={invalid} value={name} onChange={setName} maxLength={100} autoComplete="off" />
          )}
        </Field>
        <Field label="Email" required>
          {(id, invalid) => (
            <TextInput id={id} invalid={invalid} type="email" value={email} onChange={setEmail} maxLength={254} autoComplete="off" />
          )}
        </Field>
      </div>
      <div>
        <p className="mb-2 text-sm font-medium">Permissions</p>
        <PermissionEditor value={grants} onChange={setGrants} companies={companies} />
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" disabled={add.isPending || !name.trim() || !email.trim()}>
          {add.isPending ? "Adding…" : "Add and send invitation"}
        </Button>
        {add.data && (
          <span role="status" className={add.data.email_sent ? "text-sm" : "text-sm text-destructive"}>
            {add.data.message}
          </span>
        )}
        {add.error && <span className="text-sm text-destructive">{errorText(add.error)}</span>}
      </div>
    </form>
  );
}

function AccountRow({ account: a, isMe }: { account: AppUser; isMe: boolean }) {
  const queryClient = useQueryClient();
  const [message, setMessage] = useState<string | null>(null);
  const [editing, setEditing] = useState<Grants | null>(null);
  const companies = useCompanyNames();
  const act = useMutation({
    mutationFn: async (action: () => Promise<unknown>) => action(),
    onSuccess: (result) => {
      const text = (result as { message?: string } | undefined)?.message;
      setMessage(text ?? null);
      void queryClient.invalidateQueries({ queryKey: ["accounts"] });
    },
  });
  const run = (action: () => Promise<unknown>) => {
    setMessage(null);
    act.mutate(action);
  };
  const remove = () => {
    if (window.confirm(`Remove ${a.name ?? a.email}? They can no longer sign in. Their questions and tips stay.`)) {
      run(() => api.removeAccount(a.id));
    }
  };

  return (
    <li className="flex flex-wrap items-center gap-x-4 gap-y-2 p-3 text-sm">
      <div className="min-w-0 flex-1">
        <p className="font-medium">
          {a.name}
          {isMe && <span className="ml-2 text-xs text-muted-foreground">(you)</span>}
        </p>
        <p className="truncate text-muted-foreground">{a.email}</p>
        <p className="text-xs text-muted-foreground">
          {permissionSummary(a)} · {STATUS_LABEL[a.status]}
          {a.invited_at && ` · added ${formatDate(a.invited_at)}`}
          {a.last_sign_in && ` · last sign-in ${formatDate(a.last_sign_in)}`}
        </p>
        {message && <p className="mt-1 text-xs">{message}</p>}
        {act.error && <p className="mt-1 text-xs text-destructive">{errorText(act.error)}</p>}
        {editing && (
          <div className="mt-3 space-y-3">
            <PermissionEditor value={editing} onChange={setEditing} companies={companies} />
            <div className="flex gap-2">
              <Button
                size="sm"
                disabled={act.isPending}
                onClick={() => {
                  run(() => api.setPermissions(a.id, editing));
                  setEditing(null);
                }}
              >
                Save permissions
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setEditing(null)}>
                Cancel
              </Button>
            </div>
          </div>
        )}
      </div>
      <div className="flex flex-wrap gap-2">
        {a.status === "invited" && (
          <Button size="sm" variant="outline" disabled={act.isPending} onClick={() => run(() => api.resendInvitation(a.id))}>
            Resend invitation
          </Button>
        )}
        {/* Own account: nothing that could lock you out (the API refuses it too). */}
        {!isMe && (
          <>
            <Button
              size="sm"
              variant="outline"
              disabled={act.isPending}
              onClick={() =>
                setEditing(editing ? null : { permissions: a.permissions, company_permissions: a.company_permissions })
              }
            >
              Permissions
            </Button>
            {a.status === "disabled" ? (
              <Button size="sm" variant="outline" disabled={act.isPending} onClick={() => run(() => api.enableAccount(a.id))}>
                Enable
              </Button>
            ) : (
              <Button size="sm" variant="outline" disabled={act.isPending} onClick={() => run(() => api.disableAccount(a.id))}>
                Disable
              </Button>
            )}
            <Button size="sm" variant="destructive" disabled={act.isPending} onClick={remove}>
              Remove
            </Button>
          </>
        )}
      </div>
    </li>
  );
}
