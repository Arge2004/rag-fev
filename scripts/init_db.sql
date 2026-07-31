-- Habilitar extensión vectorial
CREATE EXTENSION IF NOT EXISTS vector;

-- Tabla para rastreo de documentos procesados
CREATE TABLE IF NOT EXISTS documents (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    filename      TEXT NOT NULL UNIQUE,
    title         TEXT,
    total_pages   INT,
    processed_at  TIMESTAMPTZ DEFAULT NOW(),
    metadata      JSONB DEFAULT '{}'
);

-- Tabla para almacenar chunks y embeddings
CREATE TABLE IF NOT EXISTS chunks (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id     UUID REFERENCES documents(id) ON DELETE CASCADE,
    content         TEXT NOT NULL,
    chunk_type      TEXT NOT NULL,  -- 'text', 'table', 'table_summary'
    page_numbers    INT[],
    section_header  TEXT,           -- Encabezado de sección contextualmente relevante
    parent_chunk_id UUID REFERENCES chunks(id),  -- Jerarquía parent-child
    metadata        JSONB DEFAULT '{}',
    embedding       vector(384),    -- Coincide con MiniLM-L12-v2 (384 dimensiones)
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Índices HNSW para búsqueda por similitud de coseno rápida
CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON chunks
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

-- Índices relacionales
CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_chunks_type ON chunks(chunk_type);
CREATE INDEX IF NOT EXISTS idx_chunks_section ON chunks(section_header);
