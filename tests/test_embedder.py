import pytest
from src.ingestion.embedder import generate_embedding, generate_embeddings_batch


def test_generate_single_embedding():
    text = "Facturación electrónica de venta en Colombia"
    embedding = generate_embedding(text)
    assert isinstance(embedding, list)
    assert len(embedding) == 384  # MiniLM dimension
    assert all(isinstance(x, float) for x in embedding)


def test_generate_batch_embeddings():
    texts = [
        "Requisitos de la factura electrónica",
        "Tabla 1: Plazos de transmisión",
        "Eventos en el sistema RADIAN",
    ]
    embeddings = generate_embeddings_batch(texts)
    assert len(embeddings) == 3
    for emb in embeddings:
        assert len(emb) == 384
