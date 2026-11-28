"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { api, QUESTION_TYPES, type GraphNode, type KnowledgeGraph, type QuestionType } from "@/lib/api";
import { Choice, Field } from "@/components/contribute/fields";
import { errorText } from "@/components/admin/shared";
import { KIND_COLOUR, KIND_LABEL, Network } from "@/components/admin/knowledge-graph";

export default function AdminGraphPage() {
  return (
    <Suspense fallback={null}>
      <Graph />
    </Suspense>
  );
}

function Graph() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const company = params.get("company");
  const industry = params.get("industry");
  const scope = company ? { company } : industry ? { industry } : null;
  const choose = (key: "company" | "industry", value: string | null) =>
    router.replace(value ? `${pathname}?${new URLSearchParams({ [key]: value })}` : pathname);

  const companies = useQuery({ queryKey: ["knowledge", "companies"], queryFn: api.adminCompanies });
  const industries = [...new Set((companies.data ?? []).map((c) => c.industry).filter(Boolean))].sort() as string[];
  const graph = useQuery({
    queryKey: ["knowledge", "graph", scope],
    queryFn: () => api.knowledgeGraph(scope!),
    enabled: scope !== null,
  });
  const [selected, setSelected] = useState<GraphNode | null>(null);

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Industry">
          {(id) => (
            <Choice
              id={id}
              value={industry}
              onChange={(v) => choose("industry", v)}
              options={industries.map((i) => ({ value: i, label: i }))}
              placeholder="Choose an industry"
            />
          )}
        </Field>
        <Field label="Or one company">
          {(id) => (
            <Choice
              id={id}
              value={company}
              onChange={(v) => choose("company", v)}
              options={(companies.data ?? []).map((c) => ({ value: c.name, label: c.name }))}
              placeholder="Choose a company"
            />
          )}
        </Field>
      </div>

      <div className="flex flex-wrap gap-3 text-xs text-muted-foreground">
        {(Object.keys(KIND_COLOUR) as GraphNode["kind"][]).map((k) => (
          <span key={k} className="flex items-center gap-1.5">
            <span className="size-3 rounded-full" style={{ background: KIND_COLOUR[k] }} />
            {KIND_LABEL[k]}
          </span>
        ))}
      </div>

      {!scope && <p className="text-sm text-muted-foreground">Choose an industry or a company to see its graph.</p>}
      {graph.error && <p className="text-sm text-destructive">{errorText(graph.error)}</p>}
      {graph.data?.truncated && (
        <p className="rounded border border-amber-500/50 bg-amber-500/10 p-2 text-sm">
          Showing the first {graph.data.nodes.length} of {graph.data.total_nodes} entries. Choose a single company to see everything.
        </p>
      )}
      {scope && (
        <div className="grid gap-4 lg:grid-cols-[1fr_18rem]">
          <div className="relative h-[36rem] rounded-lg border">
            {graph.isLoading && <p className="absolute inset-0 grid place-items-center text-sm text-muted-foreground">Loading…</p>}
            {graph.data && <Network data={graph.data} onSelect={setSelected} />}
          </div>
          <Details node={selected} graph={graph.data} />
        </div>
      )}
    </div>
  );
}

function Details({ node, graph }: { node: GraphNode | null; graph: KnowledgeGraph | undefined }) {
  if (!node) {
    return <aside className="rounded-lg border p-4 text-sm text-muted-foreground">Click a dot to see its details.</aside>;
  }
  // The company a role belongs to, from its incoming edge.
  const parent = graph?.edges.find((e) => e.target === node.id && e.source.startsWith("company:"));
  const parentName = parent ? graph?.nodes.find((n) => n.id === parent.source)?.label : undefined;
  const edit: Record<GraphNode["kind"], string> = {
    industry: `/admin/companies?q=${encodeURIComponent(node.ref)}`,
    company: `/admin/companies?q=${encodeURIComponent(node.ref)}`,
    role: `/admin/companies?q=${encodeURIComponent(parentName ?? "")}`,
    interviewer: `/admin/interviewers?q=${encodeURIComponent(node.label)}`,
    question: `/admin/questions?search=${encodeURIComponent(node.label.slice(0, 80))}`,
  };
  const links = graph?.edges.filter((e) => e.source === node.id || e.target === node.id).length ?? 0;

  return (
    <aside className="space-y-3 rounded-lg border p-4 text-sm">
      <p className="flex items-center gap-2 text-xs text-muted-foreground">
        <span className="size-3 rounded-full" style={{ background: KIND_COLOUR[node.kind] }} />
        {KIND_LABEL[node.kind]}
        {node.type && ` · ${QUESTION_TYPES[node.type as QuestionType] ?? node.type}`}
      </p>
      <p className="font-medium">{node.label}</p>
      {parentName && <p className="text-muted-foreground">at {parentName}</p>}
      <p className="text-muted-foreground">
        {links} connection{links === 1 ? "" : "s"} in this picture
      </p>
      <Link href={edit[node.kind]} className="inline-block underline underline-offset-2">
        {node.kind === "industry" ? "See its companies" : "Edit"}
      </Link>
    </aside>
  );
}
