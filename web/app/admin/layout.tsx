"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { ADMIN_TABS, adminTabs } from "@/lib/admin-tabs";
import { canAny } from "@/lib/permissions";
import { cn } from "@/lib/utils";

/** Admin area: tabs per permission, and a check for every tab (the API checks every action too). */
export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: 60_000 });
  const tabs = adminTabs(me.data);
  const current = ADMIN_TABS.find((tab) => tab.href === pathname);
  const allowed = current ? canAny(me.data, ...current.needs) : tabs.length > 0;

  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      <nav aria-label="Admin" className="flex flex-wrap gap-1 border-b">
        {tabs.map((tab) => (
          <Link
            key={tab.href}
            href={tab.href}
            aria-current={pathname === tab.href ? "page" : undefined}
            className={cn(
              "-mb-px border-b-2 px-3 py-2 text-sm transition-colors",
              pathname === tab.href
                ? "border-foreground font-medium"
                : "border-transparent text-muted-foreground hover:text-foreground",
            )}
          >
            {tab.label}
          </Link>
        ))}
      </nav>
      <div className="pt-6">
        {me.isLoading ? (
          <p className="text-sm text-muted-foreground">Loading…</p>
        ) : allowed ? (
          children
        ) : (
          <p className="text-sm text-muted-foreground">You do not have permission for this page.</p>
        )}
      </div>
    </div>
  );
}
