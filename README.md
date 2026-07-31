# RAG MCP Server — Normativa de Facturación Electrónica de Venta en Colombia

Servidor **MCP (Model Context Protocol)** en Python que expone herramientas de búsqueda semántica e ingesta inteligente de PDFs sobre la normativa de facturación electrónica en Colombia para ser consumido por cualquier agente LLM (Claude, Cursor, etc.).

## Características

- 📄 **Docling (IBM):** Extracción inteligente de PDFs con preservación de estructura y visión computacional para tablas.
- ✂️ **Chunking Semántico:** Las tablas se preservan como bloques Markdown atómicos y se propagan los encabezados de sección.
- 🗄️ **PostgreSQL + pgvector:** Búsqueda vectorial con índice HNSW y esquema jerárquico parent-child.
- 🧮 **Embeddings Locales:** `sentence-transformers` multilingüe por defecto, ejecutándose en CPU sin consumo de tokens ni APIs de terceros.
- ⚡ **FastMCP:** Servidor MCP de alto rendimiento con 3 herramientas clave:
  1. `search_normativa`: Búsqueda semántica de fragmentos y tablas por relevancia.
  2. `list_documents`: Listado de documentos normativos indexados.
  3. `get_chunk_context`: Recuperación de contexto amplio (parent-child) para profundizar en cualquier resultado.

---

## Requisitos

- Python >= 3.11
- PostgreSQL con extensión `pgvector` activada (vía Docker o local)

---

## Instalación

```bash
# Crear entorno virtual e instalar dependencias
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

---

## Uso del CLI

### 1. Configurar variables de entorno
Copia `.env.example` a `.env` y ajusta tus credenciales de PostgreSQL:

```bash
cp .env.example .env
```

### 2. Inicializar la Base de Datos
Ejecuta el script SQL para crear las tablas e índices en PostgreSQL:

```bash
python -m src.cli init-db
```

### 3. Ingestar un PDF
Coloca tu PDF en `data/pdfs/` o pasa la ruta directamente:

```bash
python -m src.cli ingest data/pdfs/resolucion_000165.pdf
```

### 4. Consultar Estadísticas
Verifica qué documentos y cuántos chunks han sido indexados:

```bash
python -m src.cli stats
```

### 5. Iniciar el Servidor MCP (Modo stdio)
Para conectar con clientes como Claude Desktop o Cursor:

```bash
python -m src.cli serve --transport stdio
```

---

## Estructura del Proyecto

```
rag_fev/
├── pyproject.toml              # Dependencias y metadata del paquete
├── .env.example                # Plantilla de variables de entorno
├── scripts/
│   └── init_db.sql             # Esquema PostgreSQL con pgvector y HNSW
├── src/
│   ├── config.py               # Configuración centralizada Pydantic
│   ├── cli.py                  # CLI principal con Typer
│   ├── db/
│   │   ├── connection.py       # Conexiones asyncpg + pgvector
│   │   ├── models.py           # Dataclasses (Document, Chunk, SearchResult)
│   │   └── repository.py       # CRUD y vector search por coseno
│   ├── ingestion/
│   │   ├── pdf_processor.py    # Extracción inteligente con Docling
│   │   ├── chunker.py          # Estrategias de chunking para tablas y texto
│   │   └── embedder.py         # Batch embeddings con sentence-transformers
│   └── mcp_server/
│       ├── server.py           # Entrypoint FastMCP
│       └── tools/
│           ├── search.py       # Tool: search_normativa
│           ├── documents.py    # Tool: list_documents
│           └── context.py      # Tool: get_chunk_context
└── tests/                      # Tests unitarios con pytest
```
