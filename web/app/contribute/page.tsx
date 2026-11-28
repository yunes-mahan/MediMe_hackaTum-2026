import { Suspense } from "react";
import { ContributeEntry } from "@/components/contribute/contribute-entry";

export default function ContributePage() {
  return (
    <div className="mx-auto max-w-3xl px-6 py-10">
      <h1 className="text-2xl font-bold">Contribute questions</h1>
      <p className="mt-2 text-muted-foreground">
        Share interview questions so colleagues can practice them. If the company or role
        is missing, add it here together with its questions. Everything you add is visible
        right away and recorded with your name.
      </p>
      {/* The form reads ?company=&role= from the URL; Suspense keeps the rest prerendered. */}
      <Suspense fallback={<p className="mt-6 text-sm text-muted-foreground">Loading…</p>}>
        <div className="mt-8">
          <ContributeEntry />
        </div>
      </Suspense>
    </div>
  );
}
