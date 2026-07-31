from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID
from typing import Any


@dataclass
class Document:
    id: UUID | None
    filename: str
    title: str | None
    total_pages: int
    processed_at: datetime | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Chunk:
    id: UUID | None
    document_id: UUID
    content: str
    chunk_type: str  # 'text', 'table', 'table_summary'
    page_numbers: list[int]
    section_header: str | None
    parent_chunk_id: UUID | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    embedding: list[float] | None = None
    created_at: datetime | None = None


@dataclass
class SearchResult:
    chunk_id: UUID
    document_id: UUID
    content: str
    chunk_type: str
    page_numbers: list[int]
    section_header: str | None
    parent_content: str | None
    score: float
    metadata: dict[str, Any]
