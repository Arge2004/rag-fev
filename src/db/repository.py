import json
from uuid import UUID
from typing import Any
from pgvector.utils import to_db
from src.db.connection import get_pool
from src.db.models import Document, Chunk, SearchResult


class Repository:

    @staticmethod
    async def create_document(doc: Document) -> UUID:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO documents (filename, title, total_pages, metadata)
                VALUES ($1, $2, $3, $4::jsonb)
                ON CONFLICT (filename) DO UPDATE
                    SET title = EXCLUDED.title,
                        total_pages = EXCLUDED.total_pages,
                        processed_at = NOW(),
                        metadata = EXCLUDED.metadata
                RETURNING id
                """,
                doc.filename,
                doc.title,
                doc.total_pages,
                json.dumps(doc.metadata or {}),
            )
            return row["id"]

    @staticmethod
    async def insert_chunks(chunks: list[Chunk]) -> list[UUID]:
        pool = await get_pool()
        inserted_ids = []
        async with pool.acquire() as conn:
            async with conn.transaction():
                for chunk in chunks:
                    row = await conn.fetchrow(
                        """
                        INSERT INTO chunks (
                            document_id, content, chunk_type, page_numbers,
                            section_header, parent_chunk_id, metadata, embedding
                        )
                        VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, $8)
                        RETURNING id
                        """,
                        chunk.document_id,
                        chunk.content,
                        chunk.chunk_type,
                        chunk.page_numbers,
                        chunk.section_header,
                        chunk.parent_chunk_id,
                        json.dumps(chunk.metadata or {}),
                        chunk.embedding,  # asyncpg+pgvector convierte list[float] → vector automáticamente
                    )
                    inserted_ids.append(row["id"])
        return inserted_ids

    @staticmethod
    async def vector_search(
        query_embedding: list[float],
        top_k: int = 5,
        chunk_type: str | None = None,
        section_filter: str | None = None,
    ) -> list[SearchResult]:
        pool = await get_pool()
        async with pool.acquire() as conn:
            sql = """
                SELECT 
                    c.id as chunk_id,
                    c.document_id,
                    c.content,
                    c.chunk_type,
                    c.page_numbers,
                    c.section_header,
                    p.content as parent_content,
                    1 - (c.embedding <=> $1::vector) as score,
                    c.metadata
                FROM chunks c
                LEFT JOIN chunks p ON c.parent_chunk_id = p.id
                WHERE c.embedding IS NOT NULL
            """
            params: list[Any] = [query_embedding]  # list[float] que pgvector convierte a vector
            param_idx = 2

            if chunk_type:
                sql += f" AND c.chunk_type = ${param_idx}"
                params.append(chunk_type)
                param_idx += 1

            if section_filter:
                sql += f" AND c.section_header ILIKE ${param_idx}"
                params.append(f"%{section_filter}%")
                param_idx += 1

            sql += f" ORDER BY c.embedding <=> $1::vector LIMIT ${param_idx}"
            params.append(top_k)

            rows = await conn.fetch(sql, *params)

            return [
                SearchResult(
                    chunk_id=r["chunk_id"],
                    document_id=r["document_id"],
                    content=r["content"],
                    chunk_type=r["chunk_type"],
                    page_numbers=r["page_numbers"] or [],
                    section_header=r["section_header"],
                    parent_content=r["parent_content"],
                    score=float(r["score"]),
                    metadata=json.loads(r["metadata"]) if isinstance(r["metadata"], str) else r["metadata"] or {},
                )
                for r in rows
            ]

    @staticmethod
    async def get_chunk_context(chunk_id: UUID) -> dict[str, Any] | None:
        pool = await get_pool()
        async with pool.acquire() as conn:
            chunk = await conn.fetchrow(
                "SELECT * FROM chunks WHERE id = $1", chunk_id
            )
            if not chunk:
                return None

            parent = None
            if chunk["parent_chunk_id"]:
                parent = await conn.fetchrow(
                    "SELECT id, content, section_header FROM chunks WHERE id = $1",
                    chunk["parent_chunk_id"],
                )

            children = await conn.fetch(
                "SELECT id, content, chunk_type, section_header FROM chunks WHERE parent_chunk_id = $1",
                chunk_id,
            )

            return {
                "chunk": dict(chunk),
                "parent": dict(parent) if parent else None,
                "children": [dict(c) for c in children],
            }

    @staticmethod
    async def list_documents() -> list[dict[str, Any]]:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT d.id, d.filename, d.title, d.total_pages, d.processed_at,
                       COUNT(c.id) as total_chunks
                FROM documents d
                LEFT JOIN chunks c ON d.id = c.document_id
                GROUP BY d.id
                ORDER BY d.processed_at DESC
                """
            )
            return [dict(r) for r in rows]
