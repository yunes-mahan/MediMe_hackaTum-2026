"use client";

import { useEffect, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { api, ApiError } from "@/lib/api";

/** Pages that work without signing in. */
export const PUBLIC_PATHS = ["/login", "/register"];

/** Shows the app to signed-in people; everyone else goes to the sign-in page. */
export function AuthGate({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const isPublic = PUBLIC_PATHS.includes(pathname);
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: 60_000, retry: false, enabled: !isPublic });
  const signedOut = me.error instanceof ApiError && me.error.status === 401;

  useEffect(() => {
    if (!isPublic && signedOut) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [isPublic, signedOut, pathname, router]);

  if (isPublic) return <>{children}</>;
  if (me.data) {
    return (
      <>
        {me.data.password_must_change && pathname !== "/account" && (
          <p role="status" className="border-b bg-amber-50 px-6 py-2 text-center text-sm text-amber-900 dark:bg-amber-950 dark:text-amber-200">
            You signed in with a one-time password.{" "}
            <Link href="/account" className="font-medium underline">
              Choose your own password
            </Link>
          </p>
        )}
        {children}
      </>
    );
  }
  if (me.error && !signedOut) {
    return (
      <div className="mx-auto max-w-5xl space-y-3 px-6 py-10 text-sm">
        <p className="font-medium">
          {me.error instanceof ApiError && me.error.status === 403 ? "This account has no access." : "Could not reach the app."}
        </p>
        <p className="text-muted-foreground">{(me.error as Error).message}</p>
        <button type="button" className="underline" onClick={() => window.location.reload()}>
          Try again
        </button>
      </div>
    );
  }
  return <p className="mx-auto max-w-5xl px-6 py-10 text-sm text-muted-foreground">Loading…</p>;
}
