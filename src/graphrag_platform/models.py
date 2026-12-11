"""Pydantic models for the identity / provenance contract of every graph element."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

_WS = re.compile(r"\s+")
_PUNCT = re.compile(r"[^\w\s-]")


def canonicalize(name: str) -> str:
    return _WS.sub(" ", _PUNCT.sub(" ", name.lower())).strip()


def now() -> datetime:
    return datetime.now(UTC)


class EntityBase(BaseModel):
    id: str
    tenant_id: str
    entity_type: str
    ontology_class: str
    name: str
    canonical_name: str = ""
    aliases: list[str] = []
    description: str | None = None
    source_ids: list[str] = Field(min_length=1)
    extraction_method: Literal["llm", "structured", "manual"] = "structured"
    confidence: float = Field(default=1.0, ge=0, le=1)
    resolution_cluster_id: str | None = None
    sensitivity: Literal["public", "internal", "restricted"] = "internal"
    schema_version: str = "1.0"
    pipeline_run_id: str = "unknown"
    version: int = 1
    created_at: datetime = Field(default_factory=now)
    updated_at: datetime = Field(default_factory=now)
    properties: dict[str, Any] = {}

    @model_validator(mode="after")
    def _fill_canonical(self) -> EntityBase:
        if not self.canonical_name:
            self.canonical_name = canonicalize(self.name)
        return self

    def to_neo4j(self) -> dict[str, Any]:
        d = self.model_dump(exclude={"properties"})
        d["created_at"] = self.created_at.isoformat()
        d["updated_at"] = self.updated_at.isoformat()
        d["aliases_text"] = " | ".join(self.aliases)
        d.update(self.properties)
        return d


class RelationshipBase(BaseModel):
    type: str
    start_id: str
    end_id: str
    tenant_id: str
    source_ids: list[str] = []
    evidence_text: str | None = None
    confidence: float = Field(default=1.0, ge=0, le=1)
    extraction_method: Literal["llm", "structured", "manual"] = "structured"
    pipeline_run_id: str = "unknown"
    properties: dict[str, Any] = {}


class Chunk(BaseModel):
    id: str
    document_id: str
    tenant_id: str
    index: int
    text: str
    mentions: list[str] = []


class Document(BaseModel):
    id: str
    tenant_id: str
    title: str
    doc_type: str
    text: str
    uri: str
    sensitivity: Literal["public", "internal", "restricted"] = "internal"
    mentions: list[str] = []
