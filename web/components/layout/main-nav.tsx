"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { FeedbackNavLink } from "@/components/layout/feedback-nav-link";
import { cn } from "@/lib/utils";

// In the order people use the app: learn, practise, interview, look back, give back.
const NAV = [
  { href: "/tips", label: "Tips" },
  { href: "/practice", label: "Practice" },
  { href: "/interview", label: "Live Interview" },
  { href: "/progress", label: "Progress" },
  { href: "/history", label: "History" },
  { href: "/contribute", label: "Contribute" },
];

/** Main menu; the current section is marked (also for its sub-pages). */
export function MainNav() {
  const pathname = usePathname();
  return (
    <nav aria-label="Main" className="-mx-1 flex min-w-0 items-center gap-1 overflow-x-auto text-sm">
      {NAV.map((item) => {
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
      <span className="shrink-0 px-2.5 py-1.5">
        <FeedbackNavLink />
      </span>
    </nav>
  );
}
