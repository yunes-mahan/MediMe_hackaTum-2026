"use client";

import { useState } from "react";
import { ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Choice, Field, TextArea, TextInput } from "@/components/contribute/fields";

export const SOURCE_LABEL: Record<string, string> = {
  real_interview: "Real interview",
  contributed: "Contributed",
  web: "From the web",
};

export const BORROW_LABEL: Record<string, string> = {
  generic: "Any company",
  industry: "Same industry",
  company: "This company only",
};

/** The API's message for a refused change (e.g. "This role still has 5 questions"). */
export function errorText(error: unknown): string {
  if (error instanceof ApiError) {
    const detail = (error.body as { detail?: unknown })?.detail;
    if (typeof detail === "string") return detail;
    if (error.issues.length) return error.issues.map((i) => `${i.loc.at(-1)}: ${i.msg}`).join("; ");
  }
  return error instanceof Error ? error.message : "Something went wrong";
}

export function Pill({ children }: { children: React.ReactNode }) {
  return <span className="rounded-full border px-2 py-0.5 text-xs">{children}</span>;
}

export type EditField = { key: string; label: string; value: string | null; maxLength: number; required?: boolean; multiline?: boolean; hint?: string; options?: readonly (string | { value: string; label: string })[] };

/** Small inline form for names and details; empty optional fields are sent as null. */
export function InlineEdit({
  fields,
  onSave,
  onCancel,
  pending,
  error,
}: {
  fields: EditField[];
  onSave: (changes: Record<string, string | null>) => void;
  onCancel: () => void;
  pending: boolean;
  error: unknown;
}) {
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(fields.map((f) => [f.key, f.value ?? ""])),
  );
  const missing = fields.some((f) => f.required && !values[f.key].trim());
  // Send only what changed, so an unchanged name never trips the uniqueness check.
  const changes = Object.fromEntries(
    fields
      .filter((f) => values[f.key].trim() !== (f.value ?? ""))
      .map((f) => [f.key, values[f.key].trim() || null]),
  );

  return (
    <div className="mt-3 space-y-3 rounded border bg-muted/30 p-3">
      <div className="grid gap-3 sm:grid-cols-2">
        {fields.map((f) => (
          <div key={f.key} className={f.multiline ? "sm:col-span-2" : undefined}>
            <Field label={f.label} required={f.required} hint={f.hint}>
              {(id, invalid) =>
                f.options ? (
                  <Choice
                    id={id}
                    value={values[f.key] || null}
                    onChange={(v) => setValues((s) => ({ ...s, [f.key]: v ?? "" }))}
                    options={f.options.map((o) => (typeof o === "string" ? { value: o, label: o } : o))}
                    placeholder="Not specified"
                    emptyLabel="Not specified"
                  />
                ) : f.multiline ? (
                  <TextArea id={id} invalid={invalid} value={values[f.key]} maxLength={f.maxLength} onChange={(v) => setValues((s) => ({ ...s, [f.key]: v }))} />
                ) : (
                  <TextInput id={id} invalid={invalid} value={values[f.key]} maxLength={f.maxLength} onChange={(v) => setValues((s) => ({ ...s, [f.key]: v }))} />
                )
              }
            </Field>
          </div>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <Button size="sm" disabled={pending || missing || Object.keys(changes).length === 0} onClick={() => onSave(changes)}>
          {pending ? "Saving…" : "Save"}
        </Button>
        <Button size="sm" variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
        {error ? <span className="text-sm text-destructive">{errorText(error)}</span> : null}
      </div>
    </div>
  );
}

/** Delete button; disabled with the reason when the entry still has content. */
export function DeleteButton({
  confirmText,
  blockedReason,
  onDelete,
  pending,
}: {
  confirmText: string;
  blockedReason?: string | null;
  onDelete: () => void;
  pending: boolean;
}) {
  return (
    <Button
      size="sm"
      variant="destructive"
      disabled={pending || Boolean(blockedReason)}
      title={blockedReason ?? undefined}
      onClick={() => window.confirm(confirmText) && onDelete()}
    >
      Delete
    </Button>
  );
}
