"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type RetentionDays } from "@/lib/api";
import { AuthForm } from "@/components/auth/auth-form";
import { Field, TextInput } from "@/components/form/fields";

const ROLE_LABEL = { student: "Student", tutor: "Tutor", admin: "Admin" } as const;

const KEEP: { value: string; label: string; days: RetentionDays }[] = [
  { value: "30", label: "30 days", days: 30 },
  { value: "90", label: "90 days", days: 90 },
  { value: "forever", label: "Until I delete them", days: null },
];

/** How long conversations are kept: counted from each conversation's date, for all of them. */
function KeepTime() {
  const queryClient = useQueryClient();
  const settings = useQuery({ queryKey: ["settings"], queryFn: api.getSettings });
  const change = useMutation({
    mutationFn: (days: RetentionDays) => api.setRetention(days),
    onSuccess: (data) => {
      queryClient.setQueryData(["settings"], data);
      void queryClient.invalidateQueries({ queryKey: ["my-patient-sessions"] });
    },
  });
  if (!settings.data) return null;
  const current = settings.data.retention_days === null ? "forever" : String(settings.data.retention_days);
  return (
    <div className="mx-auto max-w-sm px-6 pb-12">
      <label className="text-sm font-medium" htmlFor="keep-time">
        Keep my conversations
      </label>
      <select
        id="keep-time"
        value={current}
        disabled={change.isPending}
        onChange={(e) => change.mutate(KEEP.find((k) => k.value === e.target.value)!.days)}
        className="mt-1 h-8 w-full rounded-md border bg-background px-2 text-sm"
      >
        {KEEP.map((k) => (
          <option key={k.value} value={k.value}>
            {k.label}
          </option>
        ))}
      </select>
      <p className="mt-1 text-xs text-muted-foreground">
        Counted from each conversation&apos;s date. Older conversations are deleted with their transcript and feedback.
      </p>
      {change.error && <p className="mt-1 text-xs text-destructive">{(change.error as Error).message}</p>}
    </div>
  );
}

/** Own account: who you are, a new password, keep time. */
export default function AccountPage() {
  return (
    <>
      <PasswordForm />
      <KeepTime />
    </>
  );
}

function PasswordForm() {
  const queryClient = useQueryClient();
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: 60_000 });
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [done, setDone] = useState(false);
  const change = useMutation({
    mutationFn: () => api.changePassword(current, next),
    onSuccess: () => {
      setCurrent("");
      setNext("");
      setDone(true);
      void queryClient.invalidateQueries({ queryKey: ["me"] });
    },
  });

  return (
    <AuthForm
      title="Your account"
      lead={me.data ? `${me.data.name} · ${me.data.email} · ${ROLE_LABEL[me.data.role]}` : undefined}
      submit="Change password"
      pending={change.isPending}
      error={change.error}
      onSubmit={() => {
        setDone(false);
        change.mutate();
      }}
      footer={done ? <p role="status">Password changed. Other sign-ins have ended.</p> : undefined}
    >
      <Field label="Current password">
        {(id, invalid) => (
          <TextInput id={id} invalid={invalid} type="password" value={current} onChange={setCurrent} autoComplete="current-password" required />
        )}
      </Field>
      <Field label="New password" hint="At least 10 characters">
        {(id, invalid) => (
          <TextInput id={id} invalid={invalid} type="password" value={next} onChange={setNext} minLength={10} autoComplete="new-password" required />
        )}
      </Field>
    </AuthForm>
  );
}
