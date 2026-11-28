"use client";

import { useEffect, useState, type ReactNode } from "react";
import { usePathname } from "next/navigation";
import { EventType, InteractionStatus } from "@azure/msal-browser";
import { MsalProvider, useIsAuthenticated, useMsal } from "@azure/msal-react";
import { apiScopes, getMsal } from "@/lib/auth";

/** Pages that work without signing in (the invitation landing page). */
const PUBLIC_PATHS = ["/welcome"];

/** Sets up MSAL, then only shows the app to signed-in people. */
export function AuthGate({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const msal = getMsal();
    let cancelled = false;
    void msal
      .initialize()
      .then(() => msal.handleRedirectPromise())
      .then((result) => {
        // The account that just signed in becomes the active one.
        const account = result?.account ?? msal.getActiveAccount() ?? msal.getAllAccounts()[0];
        if (account) msal.setActiveAccount(account);
        if (!cancelled) setReady(true);
      })
      .catch((e: unknown) => {
        // Without this the page would wait on "Signing in…" forever.
        if (!cancelled) setError(e instanceof Error ? e.message : String(e));
      });
    const callbackId = msal.addEventCallback((event) => {
      if (event.eventType === EventType.LOGIN_SUCCESS && event.payload && "account" in event.payload) {
        msal.setActiveAccount(event.payload.account ?? null);
      }
    });
    return () => {
      cancelled = true;
      if (callbackId) msal.removeEventCallback(callbackId);
    };
  }, []);

  if (error) return <SignInFailed message={error} />;
  if (!ready) return <SigningIn />;
  return (
    <MsalProvider instance={getMsal()}>
      <Guard>{children}</Guard>
    </MsalProvider>
  );
}

function Guard({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const isPublic = PUBLIC_PATHS.includes(pathname);
  const signedIn = useIsAuthenticated();
  const { instance, inProgress } = useMsal();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isPublic && !signedIn && inProgress === InteractionStatus.None) {
      instance.loginRedirect({ scopes: apiScopes }).catch((e: unknown) => {
        setError(e instanceof Error ? e.message : String(e));
      });
    }
  }, [isPublic, signedIn, inProgress, instance]);

  if (isPublic || signedIn) return <>{children}</>;
  if (error) return <SignInFailed message={error} />;
  return <SigningIn />;
}

function SignInFailed({ message }: { message: string }) {
  return (
    <div className="mx-auto max-w-5xl space-y-3 px-6 py-10 text-sm">
      <p className="font-medium">Sign-in did not work.</p>
      <p className="text-muted-foreground">{message}</p>
      {/* A full reload starts the sign-in library from scratch. */}
      <button type="button" className="underline" onClick={() => window.location.reload()}>
        Try again
      </button>
    </div>
  );
}

function SigningIn() {
  return <p className="mx-auto max-w-5xl px-6 py-10 text-sm text-muted-foreground">Signing in…</p>;
}
