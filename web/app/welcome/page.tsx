"use client";

import { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useIsAuthenticated, useMsal } from "@azure/msal-react";
import { apiScopes } from "@/lib/auth";
import { Button, buttonVariants } from "@/components/ui/button";

/**
 * Landing page of the invitation email: opens Microsoft's sign-in with the email
 * filled in (the email explains how to set the first password). Public: the
 * person has no password yet.
 */
export default function WelcomePage() {
  return (
    <Suspense fallback={null}>
      <Welcome />
    </Suspense>
  );
}

function Welcome() {
  const email = useSearchParams().get("email") ?? "";
  const { instance, accounts } = useMsal();
  const signedIn = useIsAuthenticated();

  const start = () =>
    void instance.loginRedirect({ scopes: apiScopes, loginHint: email || undefined, redirectStartPage: "/" });

  return (
    <div className="mx-auto max-w-xl px-6 py-12">
      <h1 className="text-2xl font-bold tracking-tight">Welcome to Interview Prep</h1>
      <p className="mt-2 text-muted-foreground">
        Practise job interviews with an AI interviewer, using questions colleagues were really asked.
      </p>

      {signedIn ? (
        <div className="mt-8 space-y-3 rounded-lg border p-4 text-sm">
          <p>
            You are already signed in as <span className="font-medium">{accounts[0]?.username}</span>.
          </p>
          <div className="flex flex-wrap gap-2">
            <Link href="/" className={buttonVariants()}>
              Go to the app
            </Link>
            <Button variant="outline" onClick={() => void instance.logoutRedirect({ postLogoutRedirectUri: window.location.href })}>
              Sign out and use the invitation
            </Button>
          </div>
        </div>
      ) : (
        <Button className="mt-8" onClick={start}>
          Continue to sign-in
        </Button>
      )}
    </div>
  );
}
