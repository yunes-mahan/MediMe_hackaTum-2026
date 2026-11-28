import { Suspense } from "react";
import { CompanyBrowser } from "@/components/catalog/company-browser";

export default function PracticeCompaniesPage() {
  return (
    <div className="mx-auto max-w-6xl px-6 py-10">
      <h1 className="text-2xl font-bold tracking-tight">Pick a company</h1>
      <p className="mt-2 text-muted-foreground">Choose the company you&rsquo;re preparing for.</p>
      {/* The browser reads ?q= from the URL; Suspense keeps the rest prerendered. */}
      <Suspense fallback={<p className="mt-6 text-sm text-muted-foreground">Loading…</p>}>
        <CompanyBrowser next="practice" />
      </Suspense>
    </div>
  );
}
