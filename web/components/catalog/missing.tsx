"use client";

import Link from "next/link";
import { useMutation } from "@tanstack/react-query";
import { api, ApiError } from "@/lib/api";
import { Plus } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import { ResearchStatus } from "@/components/research/research-status";

const contributeHref = (params: Record<string, string>) =>
  `/contribute?${new URLSearchParams(params)}`;

const addHref = (next: "practice" | "interview", extra: Record<string, string> = {}) =>
  `/add?${new URLSearchParams({ next, ...extra })}`;

/** Same size as a company/role card, tinted so it reads as an action, not an empty slot. */
const actionCardClass =
  "flex h-full min-h-24 items-start gap-3 rounded-xl border border-primary/30 bg-primary/5 p-4 text-left transition-colors hover:border-primary hover:bg-primary/10 focus-visible:outline-2 focus-visible:outline-offset-2";

function ActionCard({ href, title, subtitle }: { href: string; title: string; subtitle: string }) {
  return (
    <Link href={href} className={actionCardClass}>
      <span className="grid size-8 shrink-0 place-items-center rounded-full bg-primary text-primary-foreground">
        <Plus className="size-4" />
      </span>
      <span>
        <span className="block font-medium">{title}</span>
        <span className="mt-1 block text-sm text-muted-foreground">{subtitle}</span>
      </span>
    </Link>
  );
}

/** First card of a company list: the company you need isn't there yet. */
export function AddCompanyCard({
  next,
  name = "",
}: {
  next: "practice" | "interview";
  /** Prefill the new company's name, e.g. what the user searched for. */
  name?: string;
}) {
  return (
    <ActionCard
      href={addHref(next, name ? { name } : {})}
      title={name ? `Add \u201c${name}\u201d` : "Add a company"}
      subtitle="Not on the list? Add it in a minute. You don't need any questions."
    />
  );
}

/** First card of a role list: the role you need isn't there yet. */
export function AddRoleCard({ company, next }: { company: string; next: "practice" | "interview" }) {
  return (
    <ActionCard
      href={addHref(next, { company })}
      title="Add a role"
      subtitle="Not on the list? Add it in a minute. You don't need any questions."
    />
  );
}

/**
 * Shown when a role has no questions of its own and no similar role at another
 * company could lend any. Offers the two honest ways forward.
 */
export function NoQuestions({
  company,
  roleId,
  roleTitle,
}: {
  company: string;
  roleId: string;
  roleTitle: string;
}) {
  const research = useMutation({ mutationFn: () => api.startResearch(roleId) });
  const refused =
    research.error instanceof ApiError
      ? ((research.error.body as { detail?: string })?.detail ?? research.error.message)
      : research.error?.message;

  return (
    <div className="space-y-4 rounded-lg border border-dashed p-6">
      <div>
        <h2 className="font-semibold">No questions for {roleTitle} yet</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Nobody has added questions for this role, and no similar role at another company has
          any we could use. You can add some yourself, or let us look for reported questions online.
        </p>
      </div>
      <div className="flex flex-wrap gap-2">
        <Link href={contributeHref({ company, role: roleId })} className={buttonVariants()}>
          Add questions
        </Link>
        <Button
          variant="outline"
          disabled={research.isPending || Boolean(research.data)}
          onClick={() => research.mutate()}
        >
          {research.isPending ? "Starting…" : "Search the web"}
        </Button>
      </div>
      {research.data && <ResearchStatus jobId={research.data.id} />}
      {refused && <p className="text-sm text-muted-foreground">{refused}</p>}
    </div>
  );
}
