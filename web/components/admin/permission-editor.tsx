"use client";

import type { Grants, Permission } from "@/lib/api";
import { PERMISSIONS, PRESETS } from "@/lib/permissions";
import { Button } from "@/components/ui/button";

/** One checkbox per permission, plus presets that fill them. */
export function PermissionEditor({ value, onChange }: { value: Grants; onChange: (grants: Grants) => void }) {
  const toggle = (p: Permission, on: boolean) =>
    onChange({ permissions: on ? [...value.permissions, p] : value.permissions.filter((x) => x !== p) });
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className="text-muted-foreground">Start from:</span>
        {PRESETS.map((preset) => (
          <Button key={preset.name} type="button" size="sm" variant="outline" onClick={() => onChange(preset.grants)}>
            {preset.name}
          </Button>
        ))}
      </div>
      <ul className="divide-y rounded-lg border">
        {PERMISSIONS.map(({ key, label, help }) => (
          <li key={key} className="p-3 text-sm">
            <label className="flex items-start gap-2">
              <input
                type="checkbox"
                className="mt-0.5"
                checked={value.permissions.includes(key)}
                onChange={(e) => toggle(key, e.target.checked)}
              />
              <span>
                <span className="font-medium">{label}</span>
                <span className="block text-xs text-muted-foreground">{help}</span>
              </span>
            </label>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Short summary, e.g. "Edit patients, Add videos". */
export function permissionSummary(grants: Grants): string {
  const parts = PERMISSIONS.filter(({ key }) => grants.permissions.includes(key)).map(({ label }) => label);
  return parts.length ? parts.join(", ") : "No admin permissions";
}
