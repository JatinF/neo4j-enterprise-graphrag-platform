"""Command line: graphrag migrate | seed | enrich | benchmark | ask | profile | token."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import get_settings


def _graph():
    from .db import Graph

    g = Graph()
    g.verify()
    return g


def _embedder(settings):
    from .embeddings import get_embedder

    return get_embedder(settings.embed_provider, settings.embed_dim)


def _datasets(scale: float):
    from .datagen import generate_finance, generate_healthcare

    return [generate_healthcare(scale=scale), generate_finance(scale=scale)]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="graphrag")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("migrate")
    s = sub.add_parser("seed")
    s.add_argument("--scale", type=float, default=1.0)
    sub.add_parser("enrich")
    b = sub.add_parser("benchmark")
    b.add_argument("--scale", type=float, default=1.0)
    b.add_argument("--out", default="results/latest")
    a = sub.add_parser("ask")
    a.add_argument("domain", choices=["healthcare", "finance"])
    a.add_argument("question")
    pr = sub.add_parser("profile")
    pr.add_argument("--out", default="docs/performance/profile_results.md")
    le = sub.add_parser("llm-eval")
    le.add_argument("--per-category", type=int, default=4)
    le.add_argument("--scale", type=float, default=1.0)
    le.add_argument("--out", default="results/llm_judge")
    t = sub.add_parser("token")
    t.add_argument("--role", default="analyst")
    t.add_argument("--sub", default="demo-user")
    args = p.parse_args(argv)
    settings = get_settings()

    if args.cmd == "token":
        from .security import TENANTS, issue_token

        print(issue_token(settings.jwt_secret, args.sub, args.role, list(TENANTS.values())))
        return 0

    graph = _graph()
    try:
        if args.cmd == "migrate":
            from .migrate import migrate

            print(json.dumps({"applied": migrate(graph)}))
        elif args.cmd == "seed":
            from .ingestion.writer import write_dataset

            for ds in _datasets(args.scale):
                print(json.dumps({"domain": ds.domain, **write_dataset(graph, ds, _embedder(settings))}))
        elif args.cmd == "enrich":
            from .gds import enrich, gds_available, summarize_communities
            from .security import TENANTS

            if not gds_available(graph):
                print("GDS plugin not available; skipping enrichment", file=sys.stderr)
                return 0
            for domain, tenant in TENANTS.items():
                info = enrich(graph, domain, tenant)
                n = summarize_communities(graph, _embedder(settings), tenant)
                print(json.dumps({"domain": domain, "communities": n, **info}, default=str))
        elif args.cmd == "benchmark":
            from .eval.benchmark import run_benchmark, run_entity_resolution_eval, write_results

            datasets = _datasets(args.scale)
            result = run_benchmark(graph, _embedder(settings), datasets)
            names = [e["name"] for d in datasets for e in d.entities
                     if e["label"] in ("Organization", "Medication", "Counterparty", "Customer")]
            er = run_entity_resolution_eval(names)
            version = graph.read("CALL dbms.components() YIELD versions, edition "
                                 "RETURN versions[0] AS v, edition AS e")[0]
            out = write_results(result, er, datasets, Path(args.out), {
                "neo4j_version": f"{version['v']} {version['e']}", "embedder":
                f"{settings.embed_provider}-{settings.embed_dim}", "scale": args.scale})
            print((out / "summary.md").read_text(encoding="utf-8"))
        elif args.cmd == "ask":
            from .explain import build_answer
            from .llm import get_llm
            from .retrieval import RouterRetriever
            from .security import TENANTS

            llm = get_llm(settings.llm_provider, settings.llm_model)
            r = RouterRetriever(graph, _embedder(settings), args.domain, llm)
            res = r.retrieve(args.question, TENANTS[args.domain])
            print(json.dumps(build_answer(graph, TENANTS[args.domain], args.question, res, llm), indent=2,
                             default=str))
        elif args.cmd == "llm-eval":
            import os

            from .eval.llm_eval import render_llm_markdown, run_llm_eval
            from .llm import OllamaLLM, get_llm

            gp, gm = settings.llm_provider, settings.llm_model
            jp = os.environ.get("JUDGE_PROVIDER", gp)
            jm = os.environ.get("JUDGE_MODEL", gm)
            generator = get_llm(gp, gm)
            judge = OllamaLLM(jm, json_mode=True) if jp == "ollama" else get_llm(jp, jm)
            out = Path(args.out)
            out.mkdir(parents=True, exist_ok=True)
            summary = run_llm_eval(graph, _embedder(settings), _datasets(args.scale), generator, judge,
                                   args.per_category)
            version = graph.read("CALL dbms.components() YIELD versions, edition "
                                 "RETURN versions[0] AS v, edition AS e")[0]
            meta = {"generator": f"{gp}:{gm}", "judge": f"{jp}:{jm}", "embedder":
                    f"{settings.embed_provider}-{settings.embed_dim}",
                    "neo4j_version": f"{version['v']} {version['e']}"}
            rows = summary.pop("rows")
            with (out / "answers.jsonl").open("w", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")
            (out / "summary.json").write_text(json.dumps({**summary, "meta": meta}, indent=2), encoding="utf-8")
            (out / "summary.md").write_text(render_llm_markdown(summary, meta), encoding="utf-8")
            print((out / "summary.md").read_text(encoding="utf-8"))
        elif args.cmd == "profile":
            from .perf import run_profiles

            Path(args.out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.out).write_text(run_profiles(graph), encoding="utf-8")
            print(Path(args.out).read_text(encoding="utf-8"))
    finally:
        graph.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
