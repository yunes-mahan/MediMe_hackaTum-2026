"use client";

import { ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";

/** The API's message for a refused change (e.g. "At least one active admin must remain"). */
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
