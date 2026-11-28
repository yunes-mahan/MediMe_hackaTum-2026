"use client";

import { useState } from "react";
import type { Grants, Permission } from "@/lib/api";
import { PERMISSIONS, PRESETS } from "@/lib/permissions";
import { Button } from "@/components/ui/button";

type Mode = "none" | "all" | "some";

function modeOf(grants: Grants, p: Permission): Mode {
  if (grants.permissions.includes(p)) return "all";
  return Object.values(grants.company_permissions).some((g) => g.includes(p)) ? "some" : "none";
}

function companiesOf(grants: Grants, p: Permission): string[] {
  return Object.entries(grants.company_permissions)
    .filter(([, g]) => g.includes(p))
    .map(([c]) => c);
}

/** Rebuild the grants with permission p set to all, none, or exactly these companies. */
function withPermission(grants: Grants, p: Permission, mode: Mode, companies: string[] = []): Grants {
  const permissions = grants.permissions.filter((x) => x !== p);
  const company_permissions: Record<string, Permission[]> = {};
  for (const [company, granted] of Object.entries(grants.company_permissions)) {
    const rest = granted.filter((x) => x !== p);
    if (rest.length) company_permissions[company] = rest;
  }
  if (mode === "all") permissions.push(p);
  if (mode === "some")
    for (const company of companies) company_permissions[company] = [...(company_permissions[company] ?? []), p];
  return { permissions, company_permissions };
}

/** Checkboxes per permission; the video and knowledge ones for all companies or chosen ones. */
export function PermissionEditor({
  value,
  onChange,
  companies,
}: {
  value: Grants;
  onChange: (grants: Grants) => void;
  companies: string[];
}) {
  // "Only some companies" picked but no company ticked yet: nothing to store, but the row stays open.
  const [pickingCompanies, setPickingCompanies] = useState<Set<Permission>>(new Set());
  const setMode = (p: Permission, mode: Mode, companies: string[] = []) => {
    setPickingCompanies((s) => {
      const next = new Set(s);
      if (mode === "some") next.add(p);
      else next.delete(p);
      return next;
    });
    onChange(withPermission(value, p, mode, companies));
  };
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className="text-muted-foreground">Start from:</span>
        {PRESETS.map((preset) => (
          <Button
            key={preset.name}
            type="button"
            size="sm"
            variant="outline"
            onClick={() => {
              setPickingCompanies(new Set());
              onChange(preset.grants);
            }}
          >
            {preset.name}
          </Button>
        ))}
      </div>
      <ul className="divide-y rounded border">
        {PERMISSIONS.map(({ key, label, help, scoped }) => {
          const stored = modeOf(value, key);
          const mode: Mode = stored === "none" && pickingCompanies.has(key) ? "some" : stored;
          const chosen = companiesOf(value, key);
          return (
            <li key={key} className="space-y-2 p-3 text-sm">
              <div className="flex flex-wrap items-center gap-3">
                <label className="flex min-w-48 flex-1 items-start gap-2">
                  <input
                    type="checkbox"
                    className="mt-0.5"
                    checked={mode !== "none"}
                    onChange={(e) => setMode(key, e.target.checked ? "all" : "none")}
                  />
                  <span>
                    <span className="font-medium">{label}</span>
                    <span className="block text-xs text-muted-foreground">{help}</span>
                  </span>
                </label>
                {scoped && mode !== "none" && (
                  <select
                    aria-label={`${label}: for which companies`}
                    value={mode}
                    onChange={(e) => setMode(key, e.target.value as Mode, e.target.value === "some" ? chosen : [])}
                    className="h-8 rounded border bg-background px-2"
                  >
                    <option value="all">All companies</option>
                    <option value="some">Only some companies</option>
                  </select>
                )}
                {!scoped && mode !== "none" && <span className="text-xs text-muted-foreground">All companies</span>}
              </div>
              {scoped && mode === "some" && (
                <fieldset className="flex flex-wrap gap-x-4 gap-y-1 pl-6">
                  <legend className="sr-only">{label}: companies</legend>
                  {companies.map((company) => (
                    <label key={company} className="flex items-center gap-1.5">
                      <input
                        type="checkbox"
                        checked={chosen.includes(company)}
                        onChange={(e) =>
                          setMode(key, "some", e.target.checked ? [...chosen, company] : chosen.filter((c) => c !== company))
                        }
                      />
                      {company}
                    </label>
                  ))}
                  {!chosen.length && <span className="text-xs text-destructive">Choose at least one company.</span>}
                </fieldset>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** Short summary, e.g. "Add videos (Volkswagen), Edit knowledge". */
export function permissionSummary(grants: Grants): string {
  const parts = PERMISSIONS.flatMap(({ key, label }) => {
    if (grants.permissions.includes(key)) return [label];
    const companies = companiesOf(grants, key);
    return companies.length ? [`${label} (${companies.join(", ")})`] : [];
  });
  return parts.length ? parts.join(", ") : "No admin permissions";
}
