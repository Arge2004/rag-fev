import asyncpg
from pgvector.asyncpg import register_vector
from pathlib import Path
from src.config import settings

_pool: asyncpg.Pool | None = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        async def init_connection(conn: asyncpg.Connection):
            # Habilitar pgvector automáticamente y registrar el codec usando el esquema real.
            await conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")

            vector_schema = await conn.fetchval(
                """
                SELECT n.nspname
                FROM pg_type t
                JOIN pg_namespace n ON n.oid = t.typnamespace
                WHERE t.typname = 'vector'
                ORDER BY CASE WHEN n.nspname = 'public' THEN 0 ELSE 1 END,
                         n.nspname
                LIMIT 1
                """
            )

            if vector_schema is None:
                raise RuntimeError("No se pudo encontrar el tipo vector después de habilitar pgvector.")

            await register_vector(conn, schema=vector_schema)

        _pool = await asyncpg.create_pool(
            dsn=settings.database_url,
            init=init_connection,
            min_size=1,
            max_size=10,
        )

        # Crear tablas si no existen (init_db.sql)
        sql_path = Path("scripts/init_db.sql")
        if sql_path.exists():
            sql_script = sql_path.read_text(encoding="utf-8")
            async with _pool.acquire() as conn:
                await conn.execute(sql_script)

    return _pool


async def close_pool():
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
