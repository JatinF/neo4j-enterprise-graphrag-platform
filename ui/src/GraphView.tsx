import cytoscape from "cytoscape";
import { useEffect, useRef } from "react";
import type { Answer } from "./api";

const COLORS: Record<string, string> = {
  Medication: "#0b5cad", Condition: "#c2410c", ResearchStudy: "#15803d", Organization: "#7c3aed",
  Policy: "#a16207", Account: "#0e7490", Customer: "#be185d", Transaction: "#475569",
};

export default function GraphView({ data }: { data: Answer["evidence_subgraph"] | null }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!ref.current || !data) return;
    const ids = new Set(data.nodes.map((n) => n.id));
    const cy = cytoscape({
      container: ref.current,
      elements: [
        ...data.nodes.map((n) => ({ data: { id: n.id, label: n.name, kind: n.label } })),
        ...data.relationships.filter((r) => ids.has(r.source) && ids.has(r.target))
          .map((r, i) => ({ data: { id: `e${i}`, source: r.source, target: r.target, label: r.type } })),
      ],
      style: [
        { selector: "node", style: { label: "data(label)", "font-size": 9, width: 18, height: 18,
          "background-color": (e: cytoscape.NodeSingular) => COLORS[e.data("kind")] ?? "#64748b" } },
        { selector: "edge", style: { label: "data(label)", "font-size": 7, width: 1.5, "curve-style": "bezier",
          "target-arrow-shape": "triangle", "line-color": "#94a3b8", "target-arrow-color": "#94a3b8" } },
      ],
      layout: { name: "cose", animate: false },
    });
    return () => cy.destroy();
  }, [data]);
  return <div id="graph" ref={ref} />;
}
