"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { api } from "@/lib/api";
import { AddCompanyCard } from "@/components/catalog/missing";
import { PickCard, pickGridClass } from "@/components/catalog/pick-card";

const PAGE_SIZE = 30;

/**
 * Searchable company list for Practice and Interview. Searching happens on the
 * server, so the list scales to many companies; the query lives in the URL.
 */
export function CompanyBrowser({ next }: { next: "practice" | "interview" }) {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const [input, setInput] = useState(params.get("q") ?? "");
  const [query, setQuery] = useState(input);

  // Debounce: search 250 ms after the last keystroke, and keep it in the URL.
  useEffect(() => {
    const id = setTimeout(() => {
      setQuery(input.trim());
      const qs = input.trim() ? `?${new URLSearchParams({ q: input.trim() })}` : "";
      router.replace(`${pathname}${qs}`, { scroll: false });
    }, 250);
    return () => clearTimeout(id);
  }, [input, pathname, router]);

  const results = useQuery({
    queryKey: ["companies", "search", query],
    queryFn: () => api.searchCompanies(query, PAGE_SIZE),
    placeholderData: keepPreviousData, // no flicker while typing
  });
  const companies = results.data?.companies ?? [];

  return (
    <div className="mt-6 space-y-4">
      <label className="relative block max-w-md">
        <span className="sr-only">Search companies</span>
        <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
        <input
          type="search"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Search by company or industry"
          maxLength={100}
          className="w-full rounded-lg border bg-background py-2 pl-9 pr-3 text-sm"
        />
      </label>

      {results.error && (
        <p className="text-sm text-destructive">Error: {(results.error as Error).message}</p>
      )}

      <div className={`${pickGridClass} md:grid-cols-2 lg:grid-cols-3`} aria-busy={results.isFetching}>
        {/* Offer to add exactly what was searched for when nothing matches. */}
        <AddCompanyCard next={next} name={query && results.isSuccess && companies.length === 0 ? query : ""} />
        {companies.map((c) => (
          <PickCard
            key={c.name}
            href={`/${next}/${encodeURIComponent(c.name)}`}
            title={c.name}
            subtitle={[c.industry, c.hq].filter(Boolean).join(" · ")}
          />
        ))}
      </div>

      {results.isSuccess && query && companies.length === 0 && (
        <p className="text-sm text-muted-foreground">
          No company matches &ldquo;{query}&rdquo;. Add it with the card above.
        </p>
      )}
      {results.data?.has_more && (
        <p className="text-sm text-muted-foreground">
          Showing the first {PAGE_SIZE} companies. Type more to narrow it down.
        </p>
      )}
    </div>
  );
}
