"""Versioned Cypher migration runner (V###__name.cypher, history stored in the graph)."""

from __future__ import annotations

import re
from pathlib import Path

from .db import Graph


def _find_migrations() -> Path:
    """MIGRATIONS_PATH, then the source checkout, then ./cypher/migrations (container WORKDIR)."""
    import os

    for p in (os.environ.get("MIGRATIONS_PATH"), Path(__file__).resolve().parents[2] / "cypher" / "migrations",
              Path.cwd() / "cypher" / "migrations"):
        if p and Path(p).is_dir() and any(Path(p).glob("V*.cypher")):
            return Path(p)
    return Path(__file__).resolve().parents[2] / "cypher" / "migrations"


DEFAULT_PATH = _find_migrations()
_COMMENT = re.compile(r"^\s*//.*$", re.MULTILINE)


def split_statements(text: str) -> list[str]:
    text = _COMMENT.sub("", text)
    return [s.strip() for s in text.split(";") if s.strip()]


def render(text: str, embed_dim: int) -> str:
    return text.replace("{{EMBED_DIM}}", str(int(embed_dim)))


def pending(files: list[Path], applied: set[str], edition: str) -> list[Path]:
    out = []
    for f in sorted(files):
        version = f.stem.split("__")[0]
        if version in applied:
            continue
        if "enterprise" in f.stem and edition == "community":
            continue
        out.append(f)
    return out


def migrate(graph: Graph, path: Path = DEFAULT_PATH) -> list[str]:
    files = list(path.glob("V*.cypher"))
    if not files:
        raise FileNotFoundError(f"no migrations found in {path}; set MIGRATIONS_PATH")
    applied = {r["v"] for r in graph.read("MATCH (m:__Migration) RETURN m.version AS v")}
    done = []
    for f in pending(files, applied, graph.settings.neo4j_edition):
        for stmt in split_statements(render(f.read_text(encoding="utf-8"), graph.settings.embed_dim)):
            graph.write(stmt)
        version = f.stem.split("__")[0]
        graph.write(
            "MERGE (m:__Migration {version:$v}) SET m.file=$f, m.applied_at=datetime()",
            v=version,
            f=f.name,
        )
        done.append(f.name)
    graph.write("CALL db.awaitIndexes(300)")
    return done
