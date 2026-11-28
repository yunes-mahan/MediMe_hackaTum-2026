"use client";

import type { FormEvent, ReactNode } from "react";
import { ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";

/** Message from the API (e.g. "Email or password is wrong"), or a general one. */
export function errorText(error: unknown): string {
  if (error instanceof ApiError) {
    const detail = (error.body as { detail?: unknown })?.detail;
    if (typeof detail === "string") return detail;
    if (error.status === 422) return "Please check the fields.";
  }
  return "Could not reach the app. Try again.";
}

/** Narrow card used by the sign-in, registration and password forms. */
export function AuthForm({
  title,
  lead,
  submit,
  pending,
  error,
  onSubmit,
  children,
  footer,
  illustrated = false,
}: {
  title: string;
  lead?: string;
  submit: string;
  pending: boolean;
  error: unknown;
  onSubmit: () => void;
  children: ReactNode;
  footer?: ReactNode;
  /** Sign-in and registration: with the illustration beside the form. */
  illustrated?: boolean;
}) {
  const handle = (e: FormEvent) => {
    e.preventDefault();
    onSubmit();
  };
  const form = (
    <div className="mx-auto w-full max-w-sm">
      <h1 className="text-2xl font-bold">{title}</h1>
      {lead && <p className="mt-2 text-sm text-muted-foreground">{lead}</p>}
      <form onSubmit={handle} className="mt-6 space-y-4">
        {children}
        {Boolean(error) && (
          <p role="alert" className="text-sm text-destructive">
            {errorText(error)}
          </p>
        )}
        <Button type="submit" className="w-full" disabled={pending}>
          {pending ? "One moment…" : submit}
        </Button>
      </form>
      {footer && <div className="mt-6 text-sm text-muted-foreground">{footer}</div>}
    </div>
  );
  if (!illustrated) return <div className="px-6 py-12">{form}</div>;
  return (
    <div className="mx-auto max-w-5xl px-6 py-8 sm:py-12">
      <div className="grid overflow-hidden rounded-3xl border bg-card md:grid-cols-2">
        <div className="relative hidden bg-teal-soft md:block">
          {/* eslint-disable-next-line @next/next/no-img-element -- static illustration */}
          <img src="/illustrations/welcome.webp" alt="" className="absolute inset-0 size-full object-cover" />
          <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/55 to-transparent p-6 text-white">
            <p className="text-lg font-semibold">Talk to patients before you meet them.</p>
            <p className="mt-1 text-sm text-white/85">Fictional patients, real conversations, honest feedback.</p>
          </div>
        </div>
        <div className="px-6 py-10 sm:px-10 sm:py-14">{form}</div>
      </div>
    </div>
  );
}
