"""Runtime configuration. Profiles: local (Docker), aura (AuraDB), k8s."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class Settings:
    profile: str = field(default_factory=lambda: _env("GRAPHRAG_PROFILE", "local"))
    neo4j_uri: str = field(default_factory=lambda: _env("NEO4J_URI", "neo4j://localhost:7687"))
    neo4j_user: str = field(default_factory=lambda: _env("NEO4J_USERNAME", "neo4j"))
    neo4j_password: str = field(default_factory=lambda: _env("NEO4J_PASSWORD", "password"))
    neo4j_database: str = field(default_factory=lambda: _env("NEO4J_DATABASE", "neo4j"))
    # community | enterprise | aura  -> controls which migrations are applied
    neo4j_edition: str = field(default_factory=lambda: _env("NEO4J_EDITION", "community"))
    embed_provider: str = field(default_factory=lambda: _env("EMBED_PROVIDER", "hashing"))
    embed_dim: int = field(default_factory=lambda: int(_env("EMBED_DIM", "256")))
    llm_provider: str = field(default_factory=lambda: _env("LLM_PROVIDER", "none"))
    llm_model: str = field(default_factory=lambda: _env("LLM_MODEL", "claude-sonnet-5-5"))
    jwt_secret: str = field(default_factory=lambda: _env("JWT_SECRET", "dev-only-change-me"))
    auth_disabled: bool = field(default_factory=lambda: _env("AUTH_DISABLED", "false").lower() == "true")
    query_timeout_s: float = field(default_factory=lambda: float(_env("QUERY_TIMEOUT_S", "5")))
    max_rows: int = field(default_factory=lambda: int(_env("MAX_ROWS", "200")))
    audit_log_path: str = field(default_factory=lambda: _env("AUDIT_LOG_PATH", "audit.log.jsonl"))


def get_settings() -> Settings:
    return Settings()
