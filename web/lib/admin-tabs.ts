import type { Permission } from "@/lib/api";
import { canAny } from "@/lib/permissions";

const KNOWLEDGE: Permission[] = ["knowledge.edit", "knowledge.delete"];
const VIDEOS: Permission[] = ["videos.add", "videos.remove"];

// Each tab is shown to whoever has one of its permissions (for any company).
export const ADMIN_TABS: { href: string; label: string; needs: Permission[] }[] = [
  { href: "/admin", label: "Overview", needs: KNOWLEDGE },
  { href: "/admin/questions", label: "Questions", needs: KNOWLEDGE },
  { href: "/admin/companies", label: "Companies & roles", needs: KNOWLEDGE },
  { href: "/admin/interviewers", label: "Interviewers", needs: KNOWLEDGE },
  { href: "/admin/good-to-know", label: "Good to know", needs: KNOWLEDGE },
  { href: "/admin/videos", label: "Videos", needs: VIDEOS },
  { href: "/admin/graph", label: "Graph", needs: KNOWLEDGE },
  { href: "/admin/users", label: "Accounts", needs: ["accounts.manage"] },
  { href: "/admin/activity", label: "Activity", needs: ["accounts.manage"] },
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
