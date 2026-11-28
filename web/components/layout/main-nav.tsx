"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

// Patients first: that is where practice, calls and progress live.
const NAV = [
  { href: "/cases", label: "Patients" },
  { href: "/progress", label: "Progress" },
  { href: "/history", label: "History" },
  { href: "/tips", label: "Tips" },
];

/** Main menu; the current section is marked (also for its sub-pages). */
export function MainNav() {
  const pathname = usePathname();
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: 60_000, retry: false });
  // Tutors and admins review conversations students share with them.
  const items = !me.data
    ? []
    : me.data.role !== "student"
      ? [...NAV.slice(0, 3), { href: "/reviews", label: "Reviews" }, ...NAV.slice(3)]
      : NAV;
  return (
    <nav aria-label="Main" className="-mx-1 flex min-w-0 items-center gap-1 overflow-x-auto text-sm">
      {items.map((item) => {
        const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "shrink-0 rounded-md px-2.5 py-1.5 transition-colors",
              active
                ? "bg-primary/10 font-medium text-primary"
                : "text-muted-foreground hover:bg-muted hover:text-foreground",
            )}
          >
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}
