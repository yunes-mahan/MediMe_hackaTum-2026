"use client";

import { useId, type ReactNode } from "react";
import { LANGUAGES, type Language } from "@/lib/api";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

// ---------- Layout ----------

const inputClass =
  "mt-1 w-full rounded border bg-background px-3 py-2 text-sm aria-[invalid=true]:border-destructive";

export function Field({
  label,
  required,
  hint,
  error,
  hideLabel = false,
  children,
}: {
  label: string;
  /** Keep the label for screen readers only (the row already shows what it is). */
  hideLabel?: boolean;
  required?: boolean;
  hint?: string;
  error?: string;
  children: (id: string, invalid: boolean) => ReactNode;
}) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className={hideLabel ? "sr-only" : "text-sm font-medium"}>
        {label}
        {required && <span className="text-destructive"> *</span>}
      </label>
      {children(id, Boolean(error))}
      {hint && !error && <p className="mt-1 text-xs text-muted-foreground">{hint}</p>}
      {error && <p className="mt-1 text-xs text-destructive">{error}</p>}
    </div>
  );
}

export function TextInput({
  value,
  onChange,
  id,
  invalid,
  ...rest
}: {
  value: string;
  onChange: (v: string) => void;
  id: string;
  invalid: boolean;
} & Omit<React.InputHTMLAttributes<HTMLInputElement>, "value" | "onChange" | "id">) {
  return (
    <input
      id={id}
      aria-invalid={invalid}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className={inputClass}
      {...rest}
    />
  );
}

export function TextArea({
  value,
  onChange,
  id,
  invalid,
  className = "",
  ...rest
}: {
  value: string;
  onChange: (v: string) => void;
  id: string;
  invalid: boolean;
} & Omit<React.TextareaHTMLAttributes<HTMLTextAreaElement>, "value" | "onChange" | "id">) {
  return (
    <textarea
      id={id}
      aria-invalid={invalid}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      {...rest}
      className={`${inputClass} min-h-[90px] resize-y ${className}`}
    />
  );
}

/** Optional fields, collapsed so the form shows only what is required. */
export function OptionalSection({ children }: { children: ReactNode }) {
  return (
    <details className="rounded border p-3 [&_summary]:cursor-pointer">
      <summary className="text-sm font-medium">More details (optional)</summary>
      <div className="mt-3 space-y-4">{children}</div>
    </details>
  );
}

// ---------- Dropdowns ----------

type Option = { value: string; label: string };
const EMPTY = "__empty__";

export function Choice({
  id,
  value,
  onChange,
  options,
  placeholder,
  emptyLabel,
  disabled,
}: {
  id: string;
  value: string | null;
  onChange: (v: string | null) => void;
  options: Option[];
  placeholder: string;
  /** If set, the user can clear the choice with this label. */
  emptyLabel?: string;
  disabled?: boolean;
}) {
  const items = emptyLabel ? [{ value: EMPTY, label: emptyLabel }, ...options] : options;
  return (
    <Select
      value={value ?? (emptyLabel ? EMPTY : null)}
      items={items}
      onValueChange={(v) => onChange(v === EMPTY || v === null ? null : v)}
      disabled={disabled}
    >
      <SelectTrigger id={id} className="mt-1 w-full">
        <SelectValue placeholder={placeholder} />
      </SelectTrigger>
      <SelectContent>
        {items.map((o) => (
          <SelectItem key={o.value} value={o.value}>
            {o.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

export const LANGUAGE_OPTIONS: Option[] = Object.entries(LANGUAGES).map(
  ([value, label]) => ({ value, label }),
);

export function LanguageField({
  value,
  onChange,
  error,
}: {
  value: Language | null;
  onChange: (v: Language | null) => void;
  error?: string;
}) {
  return (
    <Field
      label="Interview language"
      hint="Used as the default language for interviews here."
      error={error}
    >
      {(id) => (
        <Choice
          id={id}
          value={value}
          onChange={(v) => onChange(v as Language | null)}
          options={LANGUAGE_OPTIONS}
          placeholder="Not specified"
          emptyLabel="Not specified"
        />
      )}
    </Field>
  );
}

/** "" -> null, so optional fields are omitted instead of sent as empty strings. */
export function orNull(value: string): string | null {
  const trimmed = value.trim();
  return trimmed ? trimmed : null;
}
