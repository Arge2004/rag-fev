from uuid import uuid4
from src.ingestion.pdf_processor import ProcessedPDF
from src.ingestion.chunker import _fallback_chunking


def test_fallback_chunking_with_table():
    sample_markdown = """# Artículo 1. Definiciones

La factura electrónica de venta hace parte de los sistemas de facturación.

# Tabla de Plazos

| Tipo de Obligado | Plazo Máximo | Formato |
| --- | --- | --- |
| Grandes Contribuyentes | 1 de Enero | XML |
| Otros Obligados | 1 de Junio | XML |

El no cumplimiento acarrea sanciones.
"""

    mock_pdf = ProcessedPDF(
        filename="test.pdf",
        filepath=None,
        total_pages=1,
        title="Test Document",
        docling_doc=None,
        markdown_content=sample_markdown,
    )

    doc_id = uuid4()
    chunks = _fallback_chunking(mock_pdf, doc_id)

    assert len(chunks) >= 2
    types = [c.chunk_type for c in chunks]
    assert "table" in types
    assert "text" in types

    table_chunk = next(c for c in chunks if c.chunk_type == "table")
    assert "| Tipo de Obligado |" in table_chunk.content
    assert table_chunk.section_header == "Tabla de Plazos"
