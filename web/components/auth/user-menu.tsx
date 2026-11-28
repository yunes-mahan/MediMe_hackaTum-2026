"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useMsal } from "@azure/msal-react";
import { api, ApiError } from "@/lib/api";
import { adminLink } from "@/lib/admin-tabs";

/** Header: who is signed in, admin link, sign out. Shows why if the API refuses the sign-in. */
export function UserMenu() {
  const { instance, accounts } = useMsal();
  const me = useQuery({
    queryKey: ["me"],
    queryFn: api.me,
    // Signed out (e.g. on /welcome): asking would start a sign-in by itself.
    enabled: accounts.length > 0,
    staleTime: 60_000,
    retry: false,
  });

  if (accounts.length === 0) return null;
  // Named after what this person may open (e.g. "Videos" for a video editor).
  const admin = adminLink(me.data);
  const signOut = () => void instance.logoutRedirect();

  return (
    <div className="flex items-center gap-4 text-sm">
      {admin && (
        <Link href={admin.href} className="text-muted-foreground transition-colors hover:text-foreground">
          {admin.label}
        </Link>
      )}
      {me.error ? (
        <span className="max-w-64 truncate text-destructive" title={(me.error as Error).message}>
          {me.error instanceof ApiError && me.error.status === 403
            ? "Your account has no access. Ask an admin."
            : "Could not load your account. Try again later."}
        </span>
      ) : (
        <span className="text-muted-foreground">{me.data?.name ?? accounts[0].name ?? accounts[0].username}</span>
      )}
      <button type="button" onClick={signOut} className="text-muted-foreground transition-colors hover:text-foreground">
        Sign out
      </button>
    </div>
  );
}
