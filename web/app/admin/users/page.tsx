"use client";

import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError, type AccountRole, type AppUser, type Grants, type OneTimePassword } from "@/lib/api";
import { can } from "@/lib/permissions";
import { Button } from "@/components/ui/button";
import { Field, TextInput } from "@/components/form/fields";
import { PermissionEditor, permissionSummary } from "@/components/admin/permission-editor";

const NO_GRANTS: Grants = { permissions: [] };


const ROLE_LABEL: Record<AccountRole, string> = { student: "Student", tutor: "Tutor", admin: "Admin" };
const ROLES: AccountRole[] = ["student", "tutor", "admin"];

/** The one-time password, shown once, for the admin to hand over. */
function PasswordNotice({ result }: { result: OneTimePassword }) {
  return (
    <p role="status" className="rounded-md border border-amber-300 bg-amber-50 p-2 text-sm text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200">
      One-time password for {result.user.email}: <code className="font-mono font-semibold select-all">{result.password}</code>
      <br />
      Give it to them now; it is not shown again. They choose their own after signing in.
    </p>
  );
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
        People register themselves, or you add them here with a one-time password. Admins have every permission.
      </p>
      <div className="mt-8">{children}</div>
    </div>
  );
}

function AddAccount() {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<AccountRole>("student");
  const [grants, setGrants] = useState<Grants>(NO_GRANTS);
  const add = useMutation({
    mutationFn: () => api.addAccount({ name: name.trim(), email: email.trim(), role, ...grants }),
    onSuccess: () => {
      setName("");
      setEmail("");
      setRole("student");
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
      <RolePicker value={role} onChange={setRole} />
      {role !== "admin" && (
        <div>
          <p className="mb-2 text-sm font-medium">Extra permissions</p>
          <PermissionEditor value={grants} onChange={setGrants} />
        </div>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" disabled={add.isPending || !name.trim() || !email.trim()}>
          {add.isPending ? "Adding…" : "Add with one-time password"}
        </Button>
        {add.error && <span className="text-sm text-destructive">{errorText(add.error)}</span>}
      </div>
      {add.data && <PasswordNotice result={add.data} />}
    </form>
  );
}

function RolePicker({ value, onChange }: { value: AccountRole; onChange: (role: AccountRole) => void }) {
  return (
    <fieldset>
      <legend className="text-sm font-medium">Role</legend>
      <div className="mt-2 flex gap-4 text-sm">
        {ROLES.map((r) => (
          <label key={r} className="flex items-center gap-2">
            <input type="radio" checked={value === r} onChange={() => onChange(r)} />
            {ROLE_LABEL[r]}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function AccountRow({ account: a, isMe }: { account: AppUser; isMe: boolean }) {
  const queryClient = useQueryClient();
  const [oneTime, setOneTime] = useState<OneTimePassword | null>(null);
  const [editing, setEditing] = useState<Grants | null>(null);
  const act = useMutation({
    mutationFn: async (action: () => Promise<unknown>) => action(),
    onSuccess: (result) => {
      if (result && typeof result === "object" && "password" in result) setOneTime(result as OneTimePassword);
      void queryClient.invalidateQueries({ queryKey: ["accounts"] });
    },
  });
  const run = (action: () => Promise<unknown>) => {
    setOneTime(null);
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
          {ROLE_LABEL[a.role]}
          {a.role !== "admin" && ` · ${permissionSummary(a)}`} · {STATUS_LABEL[a.status]}
          {a.invited_at && ` · since ${formatDate(a.invited_at)}`}
          {a.last_sign_in && ` · last sign-in ${formatDate(a.last_sign_in)}`}
        </p>
        {oneTime && <div className="mt-2"><PasswordNotice result={oneTime} /></div>}
        {act.error && <p className="mt-1 text-xs text-destructive">{errorText(act.error)}</p>}
        {editing && (
          <div className="mt-3 space-y-3">
            <PermissionEditor value={editing} onChange={setEditing} />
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
        {/* Own account: nothing that could lock you out (the API refuses it too). */}
        {!isMe && (
          <>
            <select
              aria-label={`Role of ${a.name ?? a.email}`}
              value={a.role}
              disabled={act.isPending}
              onChange={(e) => run(() => api.setRole(a.id, e.target.value as AccountRole))}
              className="h-7 rounded-md border bg-background px-2 text-sm"
            >
              {ROLES.map((r) => (
                <option key={r} value={r}>
                  {ROLE_LABEL[r]}
                </option>
              ))}
            </select>
            <Button size="sm" variant="outline" disabled={act.isPending} onClick={() => run(() => api.newOneTimePassword(a.id))}>
              New password
            </Button>
            {a.role !== "admin" && (
            <Button
              size="sm"
              variant="outline"
              disabled={act.isPending}
              onClick={() =>
                setEditing(editing ? null : { permissions: a.permissions })
              }
            >
              Permissions
            </Button>
            )}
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
