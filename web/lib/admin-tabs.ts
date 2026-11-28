import type { Permission } from "@/lib/api";
import { canAny } from "@/lib/permissions";

const VIDEOS: Permission[] = ["videos.add", "videos.remove"];

// Each tab is shown to whoever has one of its permissions.
export const ADMIN_TABS: { href: string; label: string; needs: Permission[] }[] = [
  { href: "/admin/cases", label: "Patients", needs: ["knowledge.edit"] },
  { href: "/admin/graph", label: "Graph", needs: ["knowledge.edit"] },
  { href: "/admin/videos", label: "Videos", needs: VIDEOS },
  { href: "/admin/users", label: "Accounts", needs: ["accounts.manage"] },
  { href: "/admin/activity", label: "Activity", needs: ["accounts.manage"] },
  { href: "/admin/ai-key", label: "AI key", needs: ["maintenance"] },
  { href: "/admin/maintenance", label: "Maintenance", needs: ["maintenance"] },
];

/** The admin pages someone may open; the first one is where "Admin" in the menu goes. */
export function adminTabs(me: Parameters<typeof canAny>[0]) {
  return ADMIN_TABS.filter((tab) => canAny(me, ...tab.needs));
}

/** The menu link to the admin area: always "Manage", to the first page the person may open. */
export function adminLink(me: Parameters<typeof canAny>[0]): { href: string; label: string } | null {
  const first = adminTabs(me)[0];
  return first ? { href: first.href, label: "Manage" } : null;
}
