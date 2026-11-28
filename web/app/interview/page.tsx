import Link from "next/link";
import { Suspense } from "react";
import { CompanyBrowser } from "@/components/catalog/company-browser";

export default function InterviewCompaniesPage() {
  return (
    <div className="mx-auto max-w-6xl px-6 py-10">
      <nav className="mb-4 text-sm text-muted-foreground">
        <Link href="/" className="hover:text-foreground">
          Home
        </Link>{" "}
        &rsaquo; <span className="text-foreground">Interview</span>
      </nav>
      <h1 className="text-2xl font-bold tracking-tight">Live interview</h1>
      <p className="mt-2 text-muted-foreground">
        Pick a company to interview with. You will speak to the interviewer by voice.
      </p>
      {/* The browser reads ?q= from the URL; Suspense keeps the rest prerendered. */}
      <Suspense fallback={<p className="mt-6 text-sm text-muted-foreground">Loading…</p>}>
        <CompanyBrowser next="interview" />
      </Suspense>
    </div>
  );
}
