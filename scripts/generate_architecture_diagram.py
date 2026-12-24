"""Generate Excalidraw (.excalidraw) and matching SVG architecture diagrams."""
from __future__ import annotations

import json
import math
from pathlib import Path
from xml.sax.saxutils import escape

OUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "diagrams"
OUT_DIR.mkdir(parents=True, exist_ok=True)


class DiagramBuilder:
    def __init__(self, width: int = 1600, height: int = 1040) -> None:
        self.width = width
        self.height = height
        self.elements: list[dict] = []
        self.svg_parts: list[str] = []
        self.svg_titles: list[str] = []  # drawn last, so no arrow crosses a title
        self._id = 0

    def _next_id(self, prefix: str = "el") -> str:
        self._id += 1
        return f"{prefix}_{self._id}"

    def add_group_box(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        title: str,
        stroke: str,
        fill: str,
        title_color: str,
    ) -> str:
        rid = self._next_id("grp")
        self.elements.append(
            {
                "id": rid,
                "type": "rectangle",
                "x": x,
                "y": y,
                "width": w,
                "height": h,
                "angle": 0,
                "strokeColor": stroke,
                "backgroundColor": fill,
                "fillStyle": "solid",
                "strokeWidth": 2,
                "strokeStyle": "dashed",
                "roughness": 1,
                "opacity": 100,
                "groupIds": [],
                "roundness": {"type": 3},
                "seed": self._id * 17,
                "version": 1,
                "versionNonce": self._id * 31,
                "isDeleted": False,
                "boundElements": [],
                "updated": 1,
                "link": None,
                "locked": False,
            }
        )
        tid = self._next_id("gtxt")
        self.elements.append(
            {
                "id": tid,
                "type": "text",
                "x": x + 16,
                "y": y + 10,
                "width": w - 32,
                "height": 26,
                "angle": 0,
                "strokeColor": title_color,
                "backgroundColor": "transparent",
                "fillStyle": "solid",
                "strokeWidth": 1,
                "strokeStyle": "solid",
                "roughness": 1,
                "opacity": 100,
                "groupIds": [],
                "roundness": None,
                "seed": self._id * 19,
                "version": 1,
                "versionNonce": self._id * 37,
                "isDeleted": False,
                "boundElements": None,
                "updated": 1,
                "link": None,
                "locked": False,
                "text": title,
                "fontSize": 18,
                "fontFamily": 1,
                "textAlign": "left",
                "verticalAlign": "top",
                "containerId": None,
                "originalText": title,
                "lineHeight": 1.25,
            }
        )
        self.svg_parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="2" stroke-dasharray="8 6"/>'
        )
        self.svg_titles.append(
            f'<text x="{x + 16}" y="{y + 28}" fill="{title_color}" '
            f'stroke="{fill}" stroke-width="6" stroke-linejoin="round" paint-order="stroke" '
            f'font-size="16" font-weight="700" font-family="\'Segoe UI\', system-ui, sans-serif">'
            f"{escape(title)}</text>"
        )
        return rid

    def add_node(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        title: str,
        subtitle: str,
        stroke: str,
        fill: str,
        text_color: str = "#0f172a",
    ) -> dict:
        rid = self._next_id("node")
        tid = self._next_id("ntxt")
        full_text = f"{title}\n{subtitle}" if subtitle else title
        self.elements.append(
            {
                "id": rid,
                "type": "rectangle",
                "x": x,
                "y": y,
                "width": w,
                "height": h,
                "angle": 0,
                "strokeColor": stroke,
                "backgroundColor": fill,
                "fillStyle": "solid",
                "strokeWidth": 2,
                "strokeStyle": "solid",
                "roughness": 1,
                "opacity": 100,
                "groupIds": [],
                "roundness": {"type": 3},
                "seed": self._id * 23,
                "version": 1,
                "versionNonce": self._id * 41,
                "isDeleted": False,
                "boundElements": [{"id": tid, "type": "text"}],
                "updated": 1,
                "link": None,
                "locked": False,
            }
        )
        self.elements.append(
            {
                "id": tid,
                "type": "text",
                "x": x + 10,
                "y": y + 10,
                "width": w - 20,
                "height": h - 20,
                "angle": 0,
                "strokeColor": text_color,
                "backgroundColor": "transparent",
                "fillStyle": "solid",
                "strokeWidth": 1,
                "strokeStyle": "solid",
                "roughness": 1,
                "opacity": 100,
                "groupIds": [],
                "roundness": None,
                "seed": self._id * 29,
                "version": 1,
                "versionNonce": self._id * 43,
                "isDeleted": False,
                "boundElements": None,
                "updated": 1,
                "link": None,
                "locked": False,
                "text": full_text,
                "fontSize": 14,
                "fontFamily": 1,
                "textAlign": "center",
                "verticalAlign": "middle",
                "containerId": rid,
                "originalText": full_text,
                "lineHeight": 1.25,
            }
        )

        # SVG rendering with subtle shadow
        cx = x + w / 2
        lines = [title] + (subtitle.split("\n") if subtitle else [])
        start_y = y + (h / 2) - ((len(lines) - 1) * 9) + 4
        text_svg = []
        for idx, line in enumerate(lines):
            weight = "700" if idx == 0 else "400"
            size = "14" if idx == 0 else "11.5"
            col = text_color if idx == 0 else "#334155"
            text_svg.append(
                f'<text x="{cx}" y="{start_y + idx * 18}" text-anchor="middle" '
                f'fill="{col}" font-size="{size}" font-weight="{weight}" '
                f'font-family="\'Segoe UI\', system-ui, sans-serif">{escape(line)}</text>'
            )
        self.svg_parts.append(
            f'<rect x="{x + 2}" y="{y + 3}" width="{w}" height="{h}" rx="10" fill="#0f172a" opacity="0.06"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
            + "".join(text_svg)
        )
        return {"id": rid, "x": x, "y": y, "w": w, "h": h}

    def add_arrow(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        label: str = "",
        color: str = "#475569",
        dashed: bool = False,
        via: tuple[tuple[float, float], ...] = (),
        label_at: tuple[float, float] | None = None,
    ) -> None:
        aid = self._next_id("arr")
        path = [(x1, y1), *via, (x2, y2)]
        dx, dy = x2 - x1, y2 - y1
        self.elements.append(
            {
                "id": aid,
                "type": "arrow",
                "x": x1,
                "y": y1,
                "width": abs(dx),
                "height": abs(dy),
                "angle": 0,
                "strokeColor": color,
                "backgroundColor": "transparent",
                "fillStyle": "solid",
                "strokeWidth": 2,
                "strokeStyle": "dashed" if dashed else "solid",
                "roughness": 1,
                "opacity": 100,
                "groupIds": [],
                "roundness": None if via else {"type": 2},
                "seed": self._id * 53,
                "version": 1,
                "versionNonce": self._id * 59,
                "isDeleted": False,
                "boundElements": None,
                "updated": 1,
                "link": None,
                "locked": False,
                "points": [[px - x1, py - y1] for px, py in path],
                "lastCommittedPoint": None,
                "startBinding": None,
                "endBinding": None,
                "startArrowhead": None,
                "endArrowhead": "arrow",
            }
        )
        dash_attr = ' stroke-dasharray="6 4"' if dashed else ""
        # Compute arrowhead
        angle = math.atan2(y2 - path[-2][1], x2 - path[-2][0])
        points = " ".join(f"{px},{py}" for px, py in path)
        head_len = 9
        ax1 = x2 - head_len * math.cos(angle - math.pi / 6)
        ay1 = y2 - head_len * math.sin(angle - math.pi / 6)
        ax2 = x2 - head_len * math.cos(angle + math.pi / 6)
        ay2 = y2 - head_len * math.sin(angle + math.pi / 6)
        self.svg_parts.append(
            f'<polyline points="{points}" fill="none" stroke-linejoin="round" '
            f'stroke="{color}" stroke-width="2"{dash_attr}/>'
            f'<polygon points="{x2},{y2} {ax1:.1f},{ay1:.1f} {ax2:.1f},{ay2:.1f}" fill="{color}"/>'
        )
        if label:
            mx, my = label_at or ((x1 + x2) / 2, (y1 + y2) / 2 - 6)
            lw = max(44, len(label) * 6.5 + 10)
            self.svg_parts.append(
                f'<rect x="{mx - lw / 2:.1f}" y="{my - 11:.1f}" width="{lw:.1f}" height="16" rx="4" fill="#ffffff" opacity="0.9"/>'
                f'<text x="{mx:.1f}" y="{my + 1:.1f}" text-anchor="middle" fill="{color}" '
                f'font-size="11" font-weight="600" font-family="\'Segoe UI\', system-ui, sans-serif">'
                f"{escape(label)}</text>"
            )

    def save(self, stem: str) -> None:
        excalidraw = {
            "type": "excalidraw",
            "version": 2,
            "source": "https://github.com/JatinF/neo4j-enterprise-graphrag-platform",
            "elements": self.elements,
            "appState": {
                "gridSize": 20,
                "viewBackgroundColor": "#ffffff",
            },
            "files": {},
        }
        (OUT_DIR / f"{stem}.excalidraw").write_text(
            json.dumps(excalidraw, indent=2), encoding="utf-8"
        )

        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {self.height}" '
            f'width="{self.width}" height="{self.height}" role="img">\n'
            f"  <title>Neo4j Enterprise GraphRAG Platform reference architecture</title>\n"
            f'  <rect width="100%" height="100%" fill="#ffffff"/>\n'
            f'  <text x="40" y="42" fill="#0f172a" font-size="24" font-weight="800" '
            f'font-family="\'Segoe UI\', system-ui, sans-serif">'
            f"Neo4j Enterprise GraphRAG Platform — Reference Architecture</text>\n"
            f'  <text x="40" y="64" fill="#475569" font-size="13" '
            f'font-family="\'Segoe UI\', system-ui, sans-serif">'
            f"Unified Retrieval (R1–R6) · Cypher Guardrails · Multi-Tenant RBAC · Batch &amp; CDC Ingestion · 3-Primary Neo4j 5 Enterprise HA</text>\n"
            + "\n".join(f"  {p}" for p in self.svg_parts + self.svg_titles)
            + "\n</svg>\n"
        )
        (OUT_DIR / f"{stem}.svg").write_text(svg, encoding="utf-8")


def build_architecture() -> None:
    d = DiagramBuilder(1600, 1020)

    # 1. Clients & Edge
    d.add_group_box(40, 88, 1520, 118, "1. Clients, Integrations & Edge Ingress", "#4f46e5", "#eef2ff", "#312e81")
    ui = d.add_node(68, 128, 320, 62, "React + Cytoscape.js UI", "Chat · Evidence Subgraph · Cypher Inspector", "#4f46e5", "#ffffff", "#1e1b4b")
    ext = d.add_node(424, 128, 320, 62, "LangChain / LlamaIndex", "Framework Adapters · LangGraph Agent", "#4f46e5", "#ffffff", "#1e1b4b")
    cli = d.add_node(780, 128, 320, 62, "graphrag CLI", "migrate · seed · enrich · benchmark · profile", "#4f46e5", "#ffffff", "#1e1b4b")
    ingr = d.add_node(1136, 128, 396, 62, "TLS Ingress & AuthN", "JWT / OIDC · 5-Role RBAC · Rate Limiting", "#c2410c", "#fff7ed", "#7c2d12")

    # 2. FastAPI Control & Query Plane
    d.add_group_box(40, 236, 980, 354, "2. FastAPI Control & Query Plane (Kubernetes HPA Replicas)", "#0284c7", "#f0f9ff", "#0c4a6e")
    router = d.add_node(68, 280, 440, 66, "R6 GraphRAG Router / LangGraph Agent", "plan -> entity-link -> retrieve -> ground-check -> answer", "#0284c7", "#ffffff", "#0c4a6e")
    expl = d.add_node(544, 280, 448, 66, "Explainability & Role Redaction", "Claim-level Citations · Evidence Subgraph · Property Masking", "#0284c7", "#ffffff", "#0c4a6e")

    # Retrieval engines
    r1 = d.add_node(68, 376, 174, 72, "R1 Vector", "Cosine similarity\nchunk index", "#0369a1", "#e0f2fe", "#0c4a6e")
    r2 = d.add_node(256, 376, 174, 72, "R2 Hybrid", "Vector + Full-Text\nRRF fusion", "#0369a1", "#e0f2fe", "#0c4a6e")
    r3 = d.add_node(444, 376, 174, 72, "R3 Local Graph", "Entity-linked\nneighborhood", "#0369a1", "#e0f2fe", "#0c4a6e")
    r4 = d.add_node(632, 376, 174, 72, "R4 Text2Cypher", "Templates +\nLLM Cypher", "#0369a1", "#e0f2fe", "#0c4a6e")
    r5 = d.add_node(820, 376, 172, 72, "R5 Global", "Leiden community\nsummaries", "#0369a1", "#e0f2fe", "#0c4a6e")

    guard = d.add_node(68, 480, 560, 86, "Cypher Guardrail Gate (28-Case Red-Team Verified)", "Deny writes & admin procs · Mandatory $tenant_id scope\nBounded path hops · LIMIT injection · EXPLAIN plan check · Read-Only Tx", "#c2410c", "#fff7ed", "#7c2d12")
    audit = d.add_node(660, 480, 332, 86, "Append-Only Audit Log", "Principal · Role · Tenant · Cypher\nLatency · Blocked Security Events", "#c2410c", "#fff7ed", "#7c2d12")

    # 3. Ingestion, Ontology & CDC
    d.add_group_box(1048, 236, 512, 354, "3. Ingestion, Ontology & Streaming CDC", "#7c3aed", "#faf5ff", "#4c1d95")
    src = d.add_node(1076, 280, 456, 62, "Batch & Streaming Sources", "PDF · CSV · JSON · SQL · PostgreSQL -> Debezium -> Kafka", "#7c3aed", "#ffffff", "#3b0764")
    extr = d.add_node(1076, 366, 218, 82, "Chunk & Extract", "MiniLM-L6-v2 embed\nSimpleKGPipeline", "#7c3aed", "#ffffff", "#3b0764")
    ont = d.add_node(1314, 366, 218, 82, "Ontology Registry", "ontology.py -> OWL\nSHACL · Allow-List", "#7c3aed", "#ffffff", "#3b0764")
    er = d.add_node(1076, 474, 456, 92, "Entity Resolution & Idempotent Writer", "Blocking -> RapidFuzz + Embeddings + GDS WCC -> APOC mergeNodes\nBatched UNWIND / MERGE with Provenance Contract", "#7c3aed", "#ffffff", "#3b0764")

    # 4. Neo4j 5 Enterprise Cluster
    d.add_group_box(40, 620, 1020, 224, "4. Neo4j 5 Enterprise 3-Primary HA Cluster / Community / AuraDB", "#059669", "#ecfdf5", "#064e3b")
    dg = d.add_node(68, 666, 290, 74, "Domain Knowledge Graph", ":Entity:Medication · :Entity:Account\nTenant-scoped + Provenance", "#059669", "#ffffff", "#064e3b")
    lg = d.add_node(382, 666, 290, 74, "Lexical & Community Graph", "Document · Chunk · MENTIONS\nLeiden Communities", "#059669", "#ffffff", "#064e3b")
    idx = d.add_node(696, 666, 336, 74, "Native Indexes & Constraints", "Composite NODE KEY · Range\nFull-Text · 384-d Vector", "#059669", "#ffffff", "#064e3b")
    d.add_node(68, 756, 454, 66, "Graph Data Science (GDS) & APOC", "PageRank · Leiden · WCC · apoc.refactor.mergeNodes", "#047857", "#d1fae5", "#064e3b")
    d.add_node(546, 756, 486, 66, "3-Primary Raft Consensus & Enterprise RBAC", "Leader Failover (22.1s, 0 writes lost) · Online Backup · DB RBAC", "#047857", "#d1fae5", "#064e3b")

    # 5. LLM, Eval & Observability
    d.add_group_box(1088, 620, 472, 224, "5. LLM Providers, Eval & Observability", "#475569", "#f8fafc", "#0f172a")
    llm = d.add_node(1116, 666, 416, 52, "LLM Providers", "Anthropic Claude · OpenAI · Ollama (local)", "#475569", "#ffffff", "#0f172a")
    d.add_node(1116, 728, 416, 48, "Benchmark & LLM-as-Judge Suite", "163 Gold Qs · Unseen Holdout · RAGAS · Cohen's kappa", "#475569", "#ffffff", "#0f172a")
    d.add_node(1116, 786, 416, 44, "Observability: Prometheus · Grafana · PROFILE Studies", "", "#475569", "#ffffff", "#0f172a")

    # Footer legend
    d.add_group_box(40, 872, 1520, 114, "Measured Production-Grade Guarantees (CI-Verified)", "#64748b", "#f8fafc", "#334155")
    d.add_node(68, 912, 344, 56, "Multi-Hop Accuracy", "GraphRAG F1 0.471–1.000 vs Vector 0.169", "#059669", "#ffffff", "#064e3b")
    d.add_node(436, 912, 344, 56, "Query Optimization", "2,450x–6,300x DB-hit reduction (PROFILE)", "#0284c7", "#ffffff", "#0c4a6e")
    d.add_node(804, 912, 344, 56, "Security & Isolation", "24/24 hostile Cypher blocked · 0/100 tenant leaks", "#c2410c", "#ffffff", "#7c2d12")
    d.add_node(1172, 912, 360, 56, "HA & CDC Resilience", "0/100 writes lost on failover · Full CDC replay", "#7c3aed", "#ffffff", "#3b0764")

    # Arrows
    d.add_arrow(ui["x"] + ui["w"] / 2, ui["y"] + ui["h"], router["x"] + 160, router["y"], "HTTPS / JWT", "#4f46e5")
    d.add_arrow(ext["x"] + ext["w"] / 2, ext["y"] + ext["h"], router["x"] + 360, router["y"], "Adapters", "#4f46e5")
    d.add_arrow(cli["x"] + cli["w"] / 2, cli["y"] + cli["h"], src["x"] + 120, src["y"], "Ingest / Seed", "#7c3aed", label_at=(1004, 214))
    d.add_arrow(ingr["x"] + 120, ingr["y"] + ingr["h"], expl["x"] + 340, expl["y"], "AuthN/Z", "#c2410c", dashed=True, label_at=(1163, 214))

    d.add_arrow(router["x"] + router["w"], router["y"] + 33, expl["x"], expl["y"] + 33, "", "#0284c7")
    d.add_arrow(router["x"] + 90, router["y"] + router["h"], r1["x"] + 87, r1["y"], "", "#0284c7")
    d.add_arrow(router["x"] + 210, router["y"] + router["h"], r2["x"] + 87, r2["y"], "", "#0284c7")
    d.add_arrow(router["x"] + 330, router["y"] + router["h"], r3["x"] + 87, r3["y"], "", "#0284c7")
    d.add_arrow(router["x"] + 420, router["y"] + router["h"], r4["x"] + 87, r4["y"], "", "#0284c7")
    d.add_arrow(813, expl["y"] + expl["h"], 813, audit["y"], "audit", "#c2410c", dashed=True, label_at=(840, 364))

    d.add_arrow(r4["x"] + 87, r4["y"] + r4["h"], guard["x"] + 500, guard["y"], "validate", "#c2410c", label_at=(696, 467))
    d.add_arrow(guard["x"] + 145, guard["y"] + guard["h"], dg["x"] + 145, dg["y"], "read-only tx", "#059669")
    d.add_arrow(r1["x"], r1["y"] + 36, 620, lg["y"], "", "#059669", dashed=True, via=((54, 412), (54, 578), (620, 578)))
    d.add_arrow(r5["x"] + r5["w"], r5["y"] + 36, 1006, idx["y"], "communities", "#059669", dashed=True, via=((1006, 412),), label_at=(975, 607))

    d.add_arrow(src["x"] + 120, src["y"] + src["h"], extr["x"] + 109, extr["y"], "", "#7c3aed")
    d.add_arrow(ont["x"], ont["y"] + 41, extr["x"] + extr["w"], extr["y"] + 41, "schema", "#7c3aed", dashed=True, label_at=(1304, 462))
    d.add_arrow(extr["x"] + 109, extr["y"] + extr["h"], er["x"] + 120, er["y"], "", "#7c3aed")
    d.add_arrow(er["x"] + 140, er["y"] + er["h"], idx["x"] + 326, idx["y"], "UNWIND/MERGE", "#7c3aed", label_at=(1150, 607))

    d.add_arrow(expl["x"] + expl["w"], expl["y"] + 48, llm["x"], llm["y"] + 26, "LLM", "#475569", dashed=True, via=((1034, 328), (1034, 598), (1074, 598), (1074, 692)), label_at=(1034, 470))

    d.save("architecture")
    print(f"Wrote {OUT_DIR / 'architecture.excalidraw'} and {OUT_DIR / 'architecture.svg'}")


if __name__ == "__main__":
    build_architecture()
