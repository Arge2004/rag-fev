import sys
import asyncio
import logging
from pathlib import Path
import typer
from rich.console import Console
from rich.table import Table

from src.config import settings

# Configurar logging a stderr
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)

app = typer.Typer(
    name="rag-fev",
    help="CLI para gestión de RAG de Facturación Electrónica en Colombia",
)
console = Console()


def _resolve_pdf_path(pdf_path: str) -> Path:
    path = Path(pdf_path)
    if path.exists():
        return path

    alternate_path = Path(pdf_path.replace("data/pdfs", "data-pdfs"))
    if alternate_path.exists():
        return alternate_path

    return path


@app.command()
def init_db():
    """Inicializa la base de datos PostgreSQL con la extensión pgvector y el esquema necesario."""
    async def _init():
        import asyncpg
        console.print("[bold blue]Conectando a PostgreSQL...[/bold blue]")
        conn = await asyncpg.connect(settings.database_url)
        try:
            sql_path = Path("scripts/init_db.sql")
            if not sql_path.exists():
                console.print("[bold red]Error: No se encontró scripts/init_db.sql[/bold red]")
                raise typer.Exit(1)
            
            sql_script = sql_path.read_text(encoding="utf-8")
            console.print("[bold yellow]Ejecutando script de inicialización init_db.sql...[/bold yellow]")
            await conn.execute(sql_script)
            console.print("[bold green]✓ Base de datos inicializada correctamente.[/bold green]")
        finally:
            await conn.close()

    asyncio.run(_init())


@app.command()
def ingest(pdf_path: str):
    """Procesa e ingesta un archivo PDF en la base de datos vectorial con barras de progreso."""
    async def _ingest():
        from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn, TimeRemainingColumn
        from src.ingestion.pdf_processor import process_pdf
        from src.ingestion.chunker import create_chunks_from_pdf
        from src.ingestion.embedder import generate_embeddings_batch
        from src.db.repository import Repository
        from src.db.models import Document

        path = _resolve_pdf_path(pdf_path)
        if not path.exists():
            console.print(f"[bold red]Error: El archivo {pdf_path} no existe.[/bold red]")
            raise typer.Exit(1)

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            TimeRemainingColumn(),
            console=console,
        ) as progress:
            # Paso 1: Docling conversion por lotes de páginas con barra visual
            task_pdf = progress.add_task(f"[bold blue]🔍 Pasó 1/4: Analizando PDF página por página ({path.name})...", total=100)

            def on_pdf_progress(current_page: int, total_pages: int):
                progress.update(task_pdf, completed=current_page, total=total_pages, description=f"[bold blue]🔍 Pasó 1/4: Analizando página {current_page}/{total_pages}...")

            processed = process_pdf(path, progress_callback=on_pdf_progress)
            progress.update(task_pdf, description=f"[bold green]✓ PDF analizado exitosamente ({processed.total_pages} páginas)")

            # Paso 2: Crear documento y chunks
            task_chunk = progress.add_task("[bold blue]📝 Pasó 2/4: Registrando documento y generando chunks...", total=None)
            doc = Document(
                id=None,
                filename=processed.filename,
                title=processed.title,
                total_pages=processed.total_pages,
                metadata={"source_path": str(path.absolute())},
            )
            doc_id = await Repository.create_document(doc)

            # Limpiar chunks anteriores si el documento ya existía
            from src.db.connection import get_pool
            pool = await get_pool()
            async with pool.acquire() as conn:
                deleted_count = await conn.execute("DELETE FROM chunks WHERE document_id = $1", doc_id)
                logger.info(f"Limpieza previa: {deleted_count} chunks anteriores eliminados para {doc_id}")

            chunks = create_chunks_from_pdf(processed, doc_id)
            progress.update(task_chunk, completed=100, total=100, description=f"[bold green]✓ {len(chunks)} chunks semánticos generados")

            # Paso 3: Generar embeddings en batches con progreso visual
            batch_size = 64
            texts = [c.content for c in chunks]
            task_emb = progress.add_task("[bold blue]🧮 Pasó 3/4: Generando embeddings con MiniLM...", total=len(texts))

            all_embeddings = []
            for i in range(0, len(texts), batch_size):
                batch_texts = texts[i:i + batch_size]
                emb_batch = generate_embeddings_batch(batch_texts)
                all_embeddings.extend(emb_batch)
                progress.advance(task_emb, len(batch_texts))

            for c, emb in zip(chunks, all_embeddings):
                c.embedding = emb
            progress.update(task_emb, description="[bold green]✓ Embeddings generados con éxito")

            # Paso 4: Inserción en PostgreSQL en lotes con progreso visual
            insert_batch_size = 50
            task_db = progress.add_task("[bold blue]☁️ Pasó 4/4: Guardando chunks en Supabase (pgvector)...", total=len(chunks))
            for i in range(0, len(chunks), insert_batch_size):
                chunk_batch = chunks[i:i + insert_batch_size]
                await Repository.insert_chunks(chunk_batch)
                progress.advance(task_db, len(chunk_batch))
            progress.update(task_db, description="[bold green]✓ Chunks indexados en pgvector")

        console.print(f"\n[bold green]🎉 Ingesta completada exitosamente para {path.name} ({len(chunks)} chunks subidos a Supabase)[/bold green]\n")

    asyncio.run(_ingest())


@app.command()
def ingest_all():
    """Procesa todos los archivos PDF presentes en el directorio de entrada configurado."""
    pdf_dir = settings.pdf_directory
    if not pdf_dir.exists():
        pdf_dir.mkdir(parents=True, exist_ok=True)
        console.print(f"[yellow]Directorio {pdf_dir} creado. Coloca archivos PDF ahí.[/yellow]")
        return

    pdfs = list(pdf_dir.glob("*.pdf"))
    if not pdfs:
        console.print(f"[yellow]No se encontraron archivos PDF en {pdf_dir}[/yellow]")
        return

    console.print(f"[bold blue]Se encontraron {len(pdfs)} archivos PDF para procesar.[/bold blue]")
    for p in pdfs:
        ingest(str(p))


@app.command()
def stats():
    """Muestra estadísticas sobre los documentos y chunks indexados."""
    async def _stats():
        from src.db.repository import Repository
        docs = await Repository.list_documents()

        if not docs:
            console.print("[yellow]No hay documentos indexados en la base de datos.[/yellow]")
            return

        table = Table(title="Documentos e Ingesta RAG")
        table.add_column("ID", style="cyan")
        table.add_column("Nombre de Archivo", style="magenta")
        table.add_column("Páginas", justify="right")
        table.add_column("Total Chunks", justify="right")
        table.add_column("Fecha de Procesamiento")

        for d in docs:
            table.add_row(
                str(d["id"])[:8] + "...",
                d["filename"],
                str(d["total_pages"]),
                str(d["total_chunks"]),
                str(d["processed_at"])[:19] if d["processed_at"] else "N/A",
            )

        console.print(table)

    asyncio.run(_stats())


@app.command()
def serve(
    transport: str = typer.Option("stdio", help="Transporte del servidor MCP (stdio o http)"),
    host: str = typer.Option("0.0.0.0", help="Host para transporte http"),
    port: int = typer.Option(8000, help="Puerto para transporte http"),
):
    """Inicia el servidor MCP."""
    from src.mcp_server.server import run_server
    run_server(transport=transport, host=host, port=port)


if __name__ == "__main__":
    app()
