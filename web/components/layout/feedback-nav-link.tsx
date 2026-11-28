"use client";

import Link from "next/link";
import { useMsal } from "@azure/msal-react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

/** "Feedback" in the main menu, with the number of requests waiting for the signed-in person. */
export function FeedbackNavLink() {
  const { accounts } = useMsal();
  const signedIn = accounts.length > 0;
  // Same query as the Feedback page; the bell refreshes it when something new arrives.
  const shared = useQuery({ queryKey: ["shared"], queryFn: api.sharedWithMe, enabled: signedIn, retry: false });
  if (!signedIn) return null;
  const waiting = shared.data?.filter((item) => item.request.status === "open").length ?? 0;

  return (
    <Link
      href="/shared"
      aria-label={waiting ? `Feedback, ${waiting} waiting for you` : undefined}
      className="inline-flex items-center gap-1.5 text-muted-foreground transition-colors hover:text-foreground"
    >
      Feedback
      {waiting > 0 && (
        <span className="rounded-full bg-primary px-1.5 text-xs font-medium leading-5 text-primary-foreground">
          {waiting}
        </span>
      )}
    </Link>
  );
}
