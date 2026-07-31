import logging
from typing import Any
from src.db.repository import Repository
from src.ingestion.embedder import generate_embedding

logger = logging.getLogger(__name__)


async def search_normativa(
    query: str,
    top_k: int = 5,
    chunk_type: str | None = None,
    section_filter: str | None = None,
) -> list[dict[str, Any]]:
    """
    Busca información relevante sobre la normativa de facturación electrónica de venta en Colombia.

    Args:
        query: Pregunta o términos de búsqueda sobre facturación electrónica (ej: 'requisitos de la factura', 'plazos de transmisión', 'eventos del título valor').
        top_k: Número máximo de resultados a retornar (por defecto 5).
        chunk_type: Filtro opcional por tipo de contenido ('text' para párrafos, 'table' para tablas).
        section_filter: Filtro opcional por título o sección específica de la norma.

    Returns:
        Lista de fragmentos de la normativa con su contenido, tipo, sección, páginas y puntuación de relevancia.
    """
    try:
        # Generar embedding de la consulta
        query_vector = generate_embedding(query)

        # Buscar en pgvector
        results = await Repository.vector_search(
            query_embedding=query_vector,
            top_k=top_k,
            chunk_type=chunk_type,
            section_filter=section_filter,
        )

        return [
            {
                "chunk_id": str(r.chunk_id),
                "document_id": str(r.document_id),
                "content": r.content,
                "type": r.chunk_type,
                "section": r.section_header or "General",
                "pages": r.page_numbers,
                "relevance_score": round(r.score, 4),
                "parent_context": r.parent_content,
            }
            for r in results
        ]
    except Exception as e:
        logger.error(f"Error en search_normativa: {e}")
        return [{"error": f"Error realizando la búsqueda: {str(e)}"}]
