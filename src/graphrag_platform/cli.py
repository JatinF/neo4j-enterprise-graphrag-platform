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
    b.add_argument("--unseen", action="store_true", help="evaluate held-out paraphrased questions")
    b.add_argument("--holdout", action="store_true", help="evaluate the frozen holdout set")
    b.add_argument("--holdout2", action="store_true", help="load unseen graphs and evaluate the second holdout")
    ce = sub.add_parser("cypher-eval")
    ce.add_argument("--per-category", type=int, default=3, help="0 runs every question")
    ce.add_argument("--sets", default="original,unseen", help="comma list of original, unseen, holdout")
    ce.add_argument("--out", default="benchmarks/llm-generated-cypher/results")
    a = sub.add_parser("ask")
    a.add_argument("domain", choices=["healthcare", "finance"])
    a.add_argument("question")
    pr = sub.add_parser("profile")
    pr.add_argument("--out", default="docs/performance/profile_results.md")
    le = sub.add_parser("llm-eval")
    le.add_argument("--per-category", type=int, default=4)
    le.add_argument("--scale", type=float, default=1.0)
    le.add_argument("--out", default="results/llm_judge")
    pe = sub.add_parser("provider-eval")
    pe.add_argument("--providers", required=True, help="comma list of provider:model")
    pe.add_argument("--per-category", type=int, default=2)
    pe.add_argument("--out", default="results/llm-provider-comparison")
    se = sub.add_parser("scale-eval")
    se.add_argument("--scales", default="0.5,1,2,4")
    se.add_argument("--reps", type=int, default=5)
    se.add_argument("--duration", type=float, default=15.0)
    se.add_argument("--concurrency", default="1,4,16,32", help="comma list of total thread counts")
    se.add_argument("--processes", default="", help="also drive load from this many processes, e.g. 4")
    se.add_argument("--out", default="results/scalability")
    sec = sub.add_parser("security-eval")
    sec.add_argument("--out", default="results/security")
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
            if args.unseen:
                from .datagen.paraphrase import paraphrase_dataset

                datasets = [paraphrase_dataset(d) for d in datasets]
            if args.holdout:
                from .datagen.holdout import holdout_dataset

                datasets = [holdout_dataset(d) for d in datasets]
            if args.holdout2:
                from .datagen.holdout2 import base_datasets, holdout2_dataset
                from .ingestion.writer import write_dataset

                datasets = [holdout2_dataset(d) for d in base_datasets()]
                for ds in datasets:
                    write_dataset(graph, ds, _embedder(settings))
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
        elif args.cmd == "cypher-eval":
            from .eval.cypher_eval import render_cypher_markdown, run_cypher_eval
            from .llm import get_llm

            out = Path(args.out)
            out.mkdir(parents=True, exist_ok=True)
            if "holdout2" in args.sets.split(","):
                from .datagen.holdout2 import base_datasets
                from .ingestion.writer import write_dataset

                for ds in base_datasets():
                    write_dataset(graph, ds, _embedder(settings))
            s = run_cypher_eval(graph, _datasets(1.0), get_llm(settings.llm_provider, settings.llm_model),
                                args.per_category, tuple(args.sets.split(",")))
            version = graph.read("CALL dbms.components() YIELD versions, edition "
                                 "RETURN versions[0] AS v, edition AS e")[0]
            meta = {"model": f"{settings.llm_provider}:{settings.llm_model}",
                    "neo4j_version": f"{version['v']} {version['e']}"}
            rows = s.pop("rows")
            with (out / "per_question.jsonl").open("w", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")
            (out / "summary.json").write_text(json.dumps({**s, "meta": meta}, indent=2), encoding="utf-8")
            (out / "summary.md").write_text(render_cypher_markdown(s, meta), encoding="utf-8")
            print((out / "summary.md").read_text(encoding="utf-8"))
        elif args.cmd in ("provider-eval", "scale-eval", "security-eval"):
            version = graph.read("CALL dbms.components() YIELD versions, edition "
                                 "RETURN versions[0] AS v, edition AS e")[0]
            nv = f"{version['v']} {version['e']}"
            out = Path(args.out)
            out.mkdir(parents=True, exist_ok=True)
            if args.cmd == "provider-eval":
                from .eval.provider_eval import parse_providers, render_provider_markdown, run_provider_eval

                r = run_provider_eval(graph, _datasets(1.0), parse_providers(args.providers), args.per_category)
                md = render_provider_markdown(r, {"neo4j_version": nv})
                for name, res in r["results"].items():
                    safe = name.replace(":", "_").replace("/", "_")
                    with (out / f"{safe}.jsonl").open("w", encoding="utf-8") as f:
                        for row in res.pop("rows"):
                            f.write(json.dumps(row) + "\n")
                (out / "summary.json").write_text(json.dumps(r, indent=2), encoding="utf-8")
                (out / "summary.md").write_text(md, encoding="utf-8")
            elif args.cmd == "scale-eval":
                import os
                import platform

                from .eval.scale_eval import (
                    render_concurrency_markdown,
                    render_scale_markdown,
                    run_scale_eval,
                )

                scales = [float(x) for x in args.scales.split(",")]
                r = run_scale_eval(graph, _embedder(settings), scales, args.reps,
                                   [int(x) for x in args.concurrency.split(",")], args.duration,
                                   [int(x) for x in args.processes.split(",") if x])
                meta = {"neo4j_version": nv, "reps": args.reps, "duration_s": args.duration,
                        "runner": f"{platform.system()} {os.cpu_count()} CPU"}
                (out / "summary.json").write_text(json.dumps({**r, "meta": meta}, indent=2), encoding="utf-8")
                md = render_scale_markdown(r, meta)
                (out / "summary.md").write_text(md, encoding="utf-8")
                cdir = Path(str(out).replace("scalability", "concurrency")) if "scalability" in str(out) \
                    else out / "concurrency"
                cdir.mkdir(parents=True, exist_ok=True)
                cmd = render_concurrency_markdown(r, meta)
                (cdir / "summary.md").write_text(cmd, encoding="utf-8")
                md += "\n" + cmd
            else:
                from .eval.security_eval import render_security_markdown, run_security_eval
                from .llm import get_llm

                r = run_security_eval(graph, _embedder(settings), _datasets(1.0),
                                      get_llm(settings.llm_provider, settings.llm_model), settings.jwt_secret)
                md = render_security_markdown(r, {"neo4j_version": nv,
                                                  "llm": f"{settings.llm_provider}:{settings.llm_model}"})
                (out / "summary.json").write_text(json.dumps(r, indent=2, default=str), encoding="utf-8")
                (out / "summary.md").write_text(md, encoding="utf-8")
            print(md)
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
