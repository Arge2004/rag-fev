import logging
from typing import Any
from src.db.repository import Repository

logger = logging.getLogger(__name__)


async def list_documents() -> list[dict[str, Any]]:
    """
    Lista todos los documentos normativos indexados en el sistema RAG.

    Returns:
        Lista de documentos disponibles con título, total de páginas, fecha de procesamiento y número de fragmentos.
    """
    try:
        docs = await Repository.list_documents()
        return [
            {
                "document_id": str(d["id"]),
                "filename": d["filename"],
                "title": d["title"] or d["filename"],
                "total_pages": d["total_pages"],
                "processed_at": str(d["processed_at"]) if d["processed_at"] else None,
                "total_chunks": d["total_chunks"],
            }
            for d in docs
        ]
    except Exception as e:
        logger.error(f"Error en list_documents: {e}")
        return [{"error": f"Error obteniendo documentos: {str(e)}"}]
