"use client";

import { useEffect, useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import { TIP_KINDS, type GoodToKnowItem, type TipKind } from "@/lib/api";

const KIND_ORDER: TipKind[] = ["values", "format", "preparation"];

// Per viewer and role: open the first time, collapsed afterwards. Only a
// convenience: without storage (private window) it is simply always open.
const seenKey = (roleId: string) => `good-to-know-seen:${roleId}`;

function readSeen(roleId: string): boolean {
  try {
    return window.localStorage.getItem(seenKey(roleId)) === "1";
  } catch {
    return false;
  }
}

function markSeen(roleId: string) {
  try {
    window.localStorage.setItem(seenKey(roleId), "1");
  } catch {
    // Storage blocked: nothing to remember.
  }
}

/** What colleagues shared about the company and role, grouped by kind. Nothing when empty. */
export function GoodToKnow({ roleId, items }: { roleId: string; items: GoodToKnowItem[] }) {
  if (!items.length) return null;
  // Keyed by role: a different role starts fresh. Mounted only with entries, which
  // load in the browser, so reading storage on mount cannot differ from the server.
  return <Entries key={roleId} roleId={roleId} items={items} />;
}

function Entries({ roleId, items }: { roleId: string; items: GoodToKnowItem[] }) {
  const [open, setOpen] = useState(() => !readSeen(roleId));
  useEffect(() => markSeen(roleId), [roleId]);

  const groups = KIND_ORDER.map((kind) => ({ kind, items: items.filter((i) => i.kind === kind) })).filter(
    (g) => g.items.length,
  );

  return (
    <section className="rounded-lg border p-4 text-sm">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex w-full items-center gap-2 text-left font-medium"
      >
        {open ? <ChevronDown className="size-4" aria-hidden /> : <ChevronRight className="size-4" aria-hidden />}
        Good to know
        <span className="font-normal text-muted-foreground">from colleagues who interviewed here</span>
      </button>
      {open && (
        <div className="mt-3 space-y-3">
          {groups.map((g) => (
            <div key={g.kind}>
              <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{TIP_KINDS[g.kind]}</p>
              <ul className="mt-1 space-y-1.5">
                {g.items.map((item) => (
                  <li key={item.id} className="border-l-2 border-primary/40 pl-3">
                    {item.text}
                    {item.times_reported > 1 && (
                      <span className="text-muted-foreground"> · said by {item.times_reported} colleagues</span>
                    )}
                    {item.scope === "role" && <span className="text-muted-foreground"> · this role</span>}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
