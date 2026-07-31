import logging
from uuid import UUID
from typing import Any
from src.db.models import Chunk
from src.ingestion.pdf_processor import ProcessedPDF
from src.config import settings

logger = logging.getLogger(__name__)


NOISE_PATTERNS = [
    "resolución no.",
    "dirección de gestión",
    "carrera 8",
    "código postal",
    "www.dian.gov.co",
    "formule su petición",
    "anexo técnico de la factura electrónica",
    "versión 1.9",
    "unidad administrativa especial",
]


def clean_section_header(headings: list[str] | None) -> str | None:
    if not headings:
        return None
    filtered = []
    for h in headings:
        h_clean = h.strip()
        h_lower = h_clean.lower()
        if any(noise in h_lower for noise in NOISE_PATTERNS):
            continue
        if h_clean:
            filtered.append(h_clean)
    if not filtered:
        return None
    return " > ".join(filtered)


def create_chunks_from_pdf(
    processed_pdf: ProcessedPDF,
    document_id: UUID,
) -> list[Chunk]:
    chunks: list[Chunk] = []

    try:
        from docling.chunking import HybridChunker
        chunker = HybridChunker(max_tokens=settings.chunk_max_tokens)

        docling_docs = getattr(processed_pdf, "docling_docs", None)
        if not docling_docs:
            docling_docs = [processed_pdf.docling_doc] if processed_pdf.docling_doc else []

        global_idx = 0

        for batch_doc in docling_docs:
            if not batch_doc:
                continue
            docling_chunks = list(chunker.chunk(batch_doc))

            for d_chunk in docling_chunks:
                content = chunker.serialize(d_chunk) if hasattr(chunker, "serialize") else str(d_chunk.text)
                meta = getattr(d_chunk, "meta", None)

                page_numbers = []
                section_header = None
                chunk_type = "text"

                if meta:
                    if hasattr(meta, "doc_items"):
                        pages = set()
                        for item in meta.doc_items:
                            if hasattr(item, "prov") and item.prov:
                                for p in item.prov:
                                    if hasattr(p, "page_no"):
                                        pages.add(p.page_no)
                        page_numbers = sorted(list(pages))

                    if hasattr(meta, "headings") and meta.headings:
                        section_header = clean_section_header(meta.headings)

                if "|---" in content or "| ---" in content or content.strip().startswith("|"):
                    chunk_type = "table"

                chunk = Chunk(
                    id=None,
                    document_id=document_id,
                    content=content,
                    chunk_type=chunk_type,
                    page_numbers=page_numbers,
                    section_header=section_header,
                    parent_chunk_id=None,
                    metadata={
                        "chunk_index": global_idx,
                        "filename": processed_pdf.filename,
                    },
                )
                chunks.append(chunk)
                global_idx += 1

        logger.info(f"HybridChunker generó {len(chunks)} chunks semánticos en total")

    except Exception as e:
        logger.warning(f"Error usando HybridChunker ({e}), usando fallback por párrafos/tablas")
        chunks = _fallback_chunking(processed_pdf, document_id)

    return chunks


def _fallback_chunking(processed_pdf: ProcessedPDF, document_id: UUID) -> list[Chunk]:
    chunks: list[Chunk] = []
    lines = processed_pdf.markdown_content.split("\n")

    current_section = None
    current_buffer = []
    in_table = False
    table_buffer = []
    chunk_index = 0

    for line in lines:
        if line.startswith("#"):
            h_candidate = line.lstrip("#").strip()
            cleaned = clean_section_header([h_candidate])
            if cleaned:
                current_section = cleaned
            continue

        is_table_line = line.strip().startswith("|") or "|---" in line
        if is_table_line:
            if not in_table:
                # Guardar buffer previo
                if current_buffer:
                    content = "\n".join(current_buffer).strip()
                    if content:
                        chunks.append(
                            Chunk(
                                id=None,
                                document_id=document_id,
                                content=content,
                                chunk_type="text",
                                page_numbers=[],
                                section_header=current_section,
                                metadata={"chunk_index": chunk_index},
                            )
                        )
                        chunk_index += 1
                    current_buffer = []
                in_table = True
            table_buffer.append(line)
        else:
            if in_table:
                # Cerrar tabla atómica
                table_content = "\n".join(table_buffer).strip()
                if table_content:
                    chunks.append(
                        Chunk(
                            id=None,
                            document_id=document_id,
                            content=table_content,
                            chunk_type="table",
                            page_numbers=[],
                            section_header=current_section,
                            metadata={"chunk_index": chunk_index, "atomic_table": True},
                        )
                    )
                    chunk_index += 1
                table_buffer = []
                in_table = False

            current_buffer.append(line)
            if len("\n".join(current_buffer)) >= settings.chunk_max_tokens * 4:  # Aprox ~512 tokens
                content = "\n".join(current_buffer).strip()
                if content:
                    chunks.append(
                        Chunk(
                            id=None,
                            document_id=document_id,
                            content=content,
                            chunk_type="text",
                            page_numbers=[],
                            section_header=current_section,
                            metadata={"chunk_index": chunk_index},
                        )
                    )
                    chunk_index += 1
                current_buffer = []

    # Limpiar buffers restantes
    if in_table and table_buffer:
        table_content = "\n".join(table_buffer).strip()
        if table_content:
            chunks.append(
                Chunk(
                    id=None,
                    document_id=document_id,
                    content=table_content,
                    chunk_type="table",
                    page_numbers=[],
                    section_header=current_section,
                    metadata={"chunk_index": chunk_index, "atomic_table": True},
                )
            )
    elif current_buffer:
        content = "\n".join(current_buffer).strip()
        if content:
            chunks.append(
                Chunk(
                    id=None,
                    document_id=document_id,
                    content=content,
                    chunk_type="text",
                    page_numbers=[],
                    section_header=current_section,
                    metadata={"chunk_index": chunk_index},
                )
            )

    return chunks
