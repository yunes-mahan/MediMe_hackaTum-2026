import { Suspense } from "react";
import { AddEntry } from "@/components/contribute/add-entry";

export default function AddPage() {
  return (
    <div className="mx-auto max-w-3xl px-6 py-10">
      {/* Reads ?company=&next= from the URL; Suspense keeps the rest prerendered. */}
      <Suspense fallback={<p className="text-sm text-muted-foreground">Loading…</p>}>
        <AddEntry />
      </Suspense>
    </div>
  );
}
