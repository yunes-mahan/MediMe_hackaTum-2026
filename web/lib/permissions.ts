import type { AppUser, Grants, Permission } from "@/lib/api";

/** Labels and help, in the order shown on the accounts page. */
export const PERMISSIONS: { key: Permission; label: string; help: string; scoped: boolean }[] = [
  { key: "videos.add", label: "Add videos", help: "Upload tip videos", scoped: true },
  { key: "videos.remove", label: "Remove videos", help: "Remove videos and replace their preview", scoped: true },
  { key: "knowledge.edit", label: "Edit knowledge", help: "Questions, companies, roles, Good to know, grouping", scoped: true },
  { key: "knowledge.delete", label: "Delete knowledge", help: "Delete questions, companies, roles, Good to know", scoped: true },
  { key: "accounts.manage", label: "Manage accounts", help: "Invite, disable, remove, set permissions, see Activity", scoped: false },
  { key: "maintenance", label: "Maintenance", help: "Cleanup runs and the invitation certificate", scoped: false },
];

/** Presets only fill the checkboxes; every box stays changeable. */
export const PRESETS: { name: string; grants: Grants }[] = [
  { name: "User", grants: { permissions: [], company_permissions: {} } },
  { name: "Editor", grants: { permissions: ["videos.add", "knowledge.edit"], company_permissions: {} } },
  { name: "Admin", grants: { permissions: PERMISSIONS.map((p) => p.key), company_permissions: {} } },
];

/** Granted for all companies, or for this company. Mirrors the API, which has the final say. */
export function can(me: AppUser | undefined, permission: Permission, company?: string | null): boolean {
  if (!me) return false;
  if (me.permissions.includes(permission)) return true;
  return Boolean(company && me.company_permissions[company]?.includes(permission));
}

/** Has one of these permissions for at least one company (e.g. to show a tab). */
export function canAny(me: AppUser | undefined, ...permissions: Permission[]): boolean {
  if (!me) return false;
  return permissions.some(
    (p) => me.permissions.includes(p) || Object.values(me.company_permissions).some((granted) => granted.includes(p)),
  );
}
