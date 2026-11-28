"use client";

import { useEffect, useRef } from "react";
import type { Core } from "cytoscape";
import type { GraphNode, KnowledgeGraph } from "@/lib/api";

// Fixed colours so the legend reads the same in light and dark mode.
export const KIND_COLOUR: Record<GraphNode["kind"], string> = {
  industry: "#7c3aed",
  company: "#2563eb",
  role: "#0d9488",
  interviewer: "#d97706",
  question: "#64748b",
};
export const KIND_LABEL: Record<GraphNode["kind"], string> = {
  industry: "Industry",
  company: "Company",
  role: "Role",
  interviewer: "Interviewer",
  question: "Question",
};

/** Interactive network picture; cytoscape is loaded on first use. */
export function Network({ data, onSelect }: { data: KnowledgeGraph; onSelect: (n: GraphNode | null) => void }) {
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
          ...data.nodes.map((n) => ({
            data: { id: n.id, kind: n.kind, label: n.kind === "question" ? shorten(n.label, 40) : n.label },
          })),
          ...data.edges.map((e, i) => ({ data: { id: `e${i}`, source: e.source, target: e.target } })),
        ],
        style: [
          {
            selector: "node",
            style: {
              "background-color": (el) => KIND_COLOUR[el.data("kind") as GraphNode["kind"]],
              label: "data(label)",
              "font-size": 9,
              color: "#64748b",
              "text-valign": "bottom",
              "text-margin-y": 3,
              "text-max-width": "120px",
              "text-wrap": "ellipsis",
              width: 14,
              height: 14,
            },
          },
          { selector: 'node[kind = "industry"], node[kind = "company"]', style: { width: 26, height: 26, "font-size": 11 } },
          { selector: 'node[kind = "role"]', style: { width: 20, height: 20, "font-size": 10 } },
          { selector: "node:selected", style: { "border-width": 3, "border-color": "#0f172a" } },
          { selector: "edge", style: { width: 1, "line-color": "#cbd5e1", "curve-style": "haystack" } },
        ],
        layout: { name: "cose", animate: false, nodeRepulsion: () => 8000, idealEdgeLength: () => 60 },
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
  return <div ref={container} className="h-full w-full" aria-label="Knowledge graph" role="img" />;
}

function shorten(text: string, max: number) {
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}
