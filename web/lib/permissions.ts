import type { AppUser, Grants, Permission } from "@/lib/api";

/** Labels and help, in the order shown on the accounts page. */
export const PERMISSIONS: { key: Permission; label: string; help: string }[] = [
  { key: "knowledge.edit", label: "Edit patients", help: "Simulation settings, publish drafts, edit case data" },
  { key: "knowledge.delete", label: "Delete patients", help: "Delete patients" },
  { key: "videos.add", label: "Add videos", help: "Upload tip videos" },
  { key: "videos.remove", label: "Remove videos", help: "Remove videos and replace their preview" },
  { key: "accounts.manage", label: "Manage accounts", help: "Add, disable, remove, set roles and permissions, see Activity" },
  { key: "maintenance", label: "Maintenance", help: "Cleanup runs" },
];

/** Presets only fill the checkboxes; every box stays changeable. */
export const PRESETS: { name: string; grants: Grants }[] = [
  { name: "None", grants: { permissions: [] } },
  { name: "Editor", grants: { permissions: ["knowledge.edit", "videos.add"] } },
  { name: "Everything", grants: { permissions: PERMISSIONS.map((p) => p.key) } },
];

/** Mirrors the API, which has the final say. */
export function can(me: AppUser | undefined, permission: Permission): boolean {
  return Boolean(me?.permissions.includes(permission));
}

/** Has one of these permissions (e.g. to show a tab). */
export function canAny(me: AppUser | undefined, ...permissions: Permission[]): boolean {
  return permissions.some((p) => can(me, p));
}
