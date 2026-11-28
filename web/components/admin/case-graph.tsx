"use client";

import { useEffect, useRef } from "react";
import type { Core, NodeSingular } from "cytoscape";
import type { GraphNodeOut, CaseGraphOut } from "@/lib/api";

/** Fixed colours, so the legend reads the same in light and dark mode. */
export const NODE_KINDS: Record<string, { label: string; colour: string; size: number }> = {
  case: { label: "Patient", colour: "#0f766e", size: 34 },
  specialty: { label: "Specialty", colour: "#7c3aed", size: 24 },
  task: { label: "Conversation type", colour: "#2563eb", size: 22 },
  language: { label: "Language", colour: "#0891b2", size: 16 },
  fact_volunteered: { label: "Fact: may tell", colour: "#16a34a", size: 14 },
  fact_on_ask: { label: "Fact: when asked", colour: "#ca8a04", size: 14 },
  fact_after_trust: { label: "Fact: after trust", colour: "#dc2626", size: 14 },
  solution: { label: "Solution", colour: "#334155", size: 20 },
  document: { label: "Document today", colour: "#64748b", size: 14 },
  record: { label: "Earlier record", colour: "#475569", size: 16 },
  media: { label: "Scan, image or sound", colour: "#db2777", size: 14 },
  checklist: { label: "Checklist point", colour: "#94a3b8", size: 10 },
  scenario: { label: "Practice moment", colour: "#ea580c", size: 14 },
};

/** Interactive network picture; cytoscape is loaded on first use. */
export function CaseNetwork({ data, onSelect }: { data: CaseGraphOut; onSelect: (n: GraphNodeOut | null) => void }) {
  const container = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cy: Core | undefined;
    let cancelled = false;
    // Loaded here so the library only downloads when this tab is opened.
    void import("cytoscape").then(({ default: cytoscape }) => {
      if (cancelled || !container.current) return;
      const byId = new Map(data.nodes.map((n) => [n.id, n]));
      cy = cytoscape({
        container: container.current,
        elements: [
          ...data.nodes.map((n) => ({ data: { id: n.id, kind: n.kind, label: n.label } })),
          ...data.edges.map((e, i) => ({ data: { id: `e${i}`, source: e.source, target: e.target, label: e.label } })),
        ],
        style: [
          {
            selector: "node",
            style: {
              "background-color": (el: NodeSingular) => NODE_KINDS[el.data("kind")]?.colour ?? "#94a3b8",
              width: (el: NodeSingular) => NODE_KINDS[el.data("kind")]?.size ?? 14,
              height: (el: NodeSingular) => NODE_KINDS[el.data("kind")]?.size ?? 14,
              label: "data(label)",
              "font-size": 9,
              color: "#475569",
              "text-valign": "bottom",
              "text-margin-y": 3,
              "text-max-width": "130px",
              "text-wrap": "ellipsis",
            },
          },
          { selector: 'node[kind = "case"]', style: { "font-size": 12, "font-weight": "bold", color: "#0f172a" } },
          { selector: 'node[kind = "checklist"]', style: { label: "" } },
          { selector: "node:selected", style: { "border-width": 3, "border-color": "#0f172a" } },
          { selector: "edge", style: { width: 1, "line-color": "#cbd5e1", "curve-style": "bezier" } },
        ],
        layout: { name: "cose", animate: false, nodeRepulsion: () => 9000, idealEdgeLength: () => 70 },
        wheelSensitivity: 0.3,
      });
      cy.on("tap", "node", (evt) => onSelect(byId.get(evt.target.id()) ?? null));
      cy.on("tap", (evt) => evt.target === cy && onSelect(null));
    });
    return () => {
      cancelled = true;
      cy?.destroy();
    };
  }, [data, onSelect]);

  // Sized by its parent: cytoscape forces its container to position: relative.
  return <div ref={container} className="size-full" role="img" aria-label="Graph of the patient case" />;
}
