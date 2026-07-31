import logging
from uuid import UUID
from typing import Any
from src.db.models import Chunk
from src.ingestion.pdf_processor import ProcessedPDF
from src.config import settings

logger = logging.getLogger(__name__)


def create_chunks_from_pdf(
    processed_pdf: ProcessedPDF,
    document_id: UUID,
) -> list[Chunk]:
    chunks: list[Chunk] = []
    docling_doc = processed_pdf.docling_doc

    try:
        from docling.chunking import HybridChunker
        chunker = HybridChunker(max_tokens=settings.chunk_max_tokens)
        docling_chunks = list(chunker.chunk(docling_doc))
        logger.info(f"HybridChunker generó {len(docling_chunks)} chunks semánticos")

        for idx, d_chunk in enumerate(docling_chunks):
            # Extraer metadatos del chunk de Docling
            content = chunker.serialize(d_chunk) if hasattr(chunker, "serialize") else str(d_chunk.text)
            meta = getattr(d_chunk, "meta", None)
            
            page_numbers = []
            section_header = None
            chunk_type = "text"

            if meta:
                # Extraer páginas si están disponibles
                if hasattr(meta, "doc_items"):
                    pages = set()
                    for item in meta.doc_items:
                        if hasattr(item, "prov") and item.prov:
                            for p in item.prov:
                                if hasattr(p, "page_no"):
                                    pages.add(p.page_no)
                    page_numbers = sorted(list(pages))

                # Extraer encabezados de sección
                if hasattr(meta, "headings") and meta.headings:
                    section_header = " > ".join(meta.headings)

            # Detectar si el contenido contiene una tabla (por sintaxis Markdown | ... |)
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
                    "chunk_index": idx,
                    "filename": processed_pdf.filename,
                },
            )
            chunks.append(chunk)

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
            current_section = line.lstrip("#").strip()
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
