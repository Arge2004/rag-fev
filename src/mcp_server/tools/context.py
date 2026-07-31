import logging
from uuid import UUID
from typing import Any
from src.db.repository import Repository

logger = logging.getLogger(__name__)


async def get_chunk_context(chunk_id: str) -> dict[str, Any]:
    """
    Obtiene el contexto ampliado de un fragmento específico, incluyendo su contenido padre y fragmentos vecinos.
    Útil cuando un resultado de búsqueda (como una tabla) necesita entenderse en el contexto completo de su sección.

    Args:
        chunk_id: ID único del fragmento (UUID).

    Returns:
        Diccionario con el fragmento consultado, su contexto padre y fragmentos hijos si existen.
    """
    try:
        uid = UUID(chunk_id)
        context_data = await Repository.get_chunk_context(uid)
        if not context_data:
            return {"error": f"No se encontró el chunk con ID {chunk_id}"}

        chunk = context_data["chunk"]
        parent = context_data["parent"]
        children = context_data["children"]

        return {
            "chunk_id": str(chunk["id"]),
            "content": chunk["content"],
            "type": chunk["chunk_type"],
            "section": chunk["section_header"],
            "pages": chunk["page_numbers"],
            "parent_section": {
                "id": str(parent["id"]),
                "content": parent["content"],
                "section": parent["section_header"],
            } if parent else None,
            "child_chunks": [
                {
                    "id": str(c["id"]),
                    "content": c["content"],
                    "type": c["chunk_type"],
                }
                for c in children
            ],
        }
    except ValueError:
        return {"error": "El chunk_id proporcionado no es un UUID válido"}
    except Exception as e:
        logger.error(f"Error en get_chunk_context: {e}")
        return {"error": f"Error obteniendo el contexto: {str(e)}"}
