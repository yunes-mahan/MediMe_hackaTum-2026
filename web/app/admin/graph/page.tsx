"use client";

import { Suspense, useCallback, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { api, type GraphNodeOut } from "@/lib/api";
import { errorText } from "@/components/auth/auth-form";
import { CaseNetwork, NODE_KINDS } from "@/components/admin/case-graph";

export default function AdminGraphPage() {
  return (
    <Suspense fallback={null}>
      <Graph />
    </Suspense>
  );
}

/** Admin: the graph of one patient (everything it is made of) or of all patients. */
function Graph() {
  const router = useRouter();
  const pathname = usePathname();
  const caseId = useSearchParams().get("case") ?? "";
  const cases = useQuery({ queryKey: ["admin-cases"], queryFn: api.adminCases });
  const graph = useQuery({ queryKey: ["admin-graph", caseId], queryFn: () => api.caseGraph(caseId || undefined) });
  const [selected, setSelected] = useState<GraphNodeOut | null>(null);
  const choose = useCallback(
    (id: string) => {
      setSelected(null);
      router.replace(id ? `${pathname}?case=${encodeURIComponent(id)}` : pathname);
    },
    [router, pathname],
  );
  const onSelect = useCallback((n: GraphNodeOut | null) => setSelected(n), []);
  const kinds = [...new Set((graph.data?.nodes ?? []).map((n) => n.kind))];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2 text-sm">
          <span className="font-medium">Show</span>
          <select value={caseId} onChange={(e) => choose(e.target.value)} className="rounded-lg border bg-background px-2 py-1.5">
            <option value="">All patients</option>
            {(cases.data ?? []).map((c) => (
              <option key={c.id} value={c.id}>
                {c.title} ({c.patient_name})
              </option>
            ))}
          </select>
        </label>
        {caseId && (
          <Link href={`/admin/cases/${encodeURIComponent(caseId)}`} className="text-sm font-medium text-primary hover:underline">
            Edit this patient
          </Link>
        )}
      </div>
      {graph.error && <p className="text-sm text-destructive">{errorText(graph.error)}</p>}
      <div className="grid gap-4 lg:grid-cols-[1fr_18rem]">
        <div className="h-[36rem] overflow-hidden rounded-2xl border bg-card">
          {graph.data && <CaseNetwork data={graph.data} onSelect={onSelect} />}
        </div>
        <aside className="space-y-4 text-sm">
          <div className="rounded-2xl border bg-card p-4">
            {selected ? (
              <>
                <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  {NODE_KINDS[selected.kind]?.label ?? selected.kind}
                </p>
                <p className="mt-1 font-medium">{selected.label}</p>
                {selected.detail && selected.detail !== selected.label && <p className="mt-1 text-muted-foreground">{selected.detail}</p>}
                {selected.case_id && (
                  <div className="mt-2 flex gap-3">
                    {!caseId && (
                      <button type="button" onClick={() => choose(selected.case_id!)} className="font-medium text-primary hover:underline">
                        Show its graph
                      </button>
                    )}
                    <Link href={`/admin/cases/${encodeURIComponent(selected.case_id)}`} className="font-medium text-primary hover:underline">
                      Edit
                    </Link>
                  </div>
                )}
              </>
            ) : (
              <p className="text-muted-foreground">
                {caseId ? "Click a node to see it. Drag to move, scroll to zoom." : "Click a patient to see it or open its graph."}
              </p>
            )}
          </div>
          <ul className="space-y-1.5 rounded-2xl border bg-card p-4" aria-label="Legend">
            {kinds.map((k) => (
              <li key={k} className="flex items-center gap-2">
                <span className="size-3 shrink-0 rounded-full" style={{ background: NODE_KINDS[k]?.colour ?? "#94a3b8" }} />
                {NODE_KINDS[k]?.label ?? k}
                <span className="ml-auto text-xs text-muted-foreground">{graph.data?.nodes.filter((n) => n.kind === k).length}</span>
              </li>
            ))}
          </ul>
        </aside>
      </div>
    </div>
  );
}
