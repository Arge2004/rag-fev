import sys
import logging
from fastmcp import FastMCP
from src.config import settings
from src.mcp_server.tools.search import search_normativa
from src.mcp_server.tools.documents import list_documents
from src.mcp_server.tools.context import get_chunk_context

# Configurar logging a stderr (REGLA CRÍTICA para stdio)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("mcp_server")

# Inicializar servidor FastMCP
mcp = FastMCP(
    name="RAG Normativa Facturación Electrónica Colombia",
    instructions=(
        "Servidor MCP especializado en la normativa de facturación electrónica de venta en Colombia. "
        "Permite buscar fragmentos normativos, tablas explicativas y artículos legales para responder "
        "consultas especializadas de agentes de IA."
    ),
)

# Registrar herramientas
mcp.tool(search_normativa)
mcp.tool(list_documents)
mcp.tool(get_chunk_context)


def run_server(transport: str | None = None, host: str | None = None, port: int | None = None):
    chosen_transport = transport or settings.mcp_transport
    logger.info(f"Iniciando Servidor MCP con transporte: {chosen_transport}")

    if chosen_transport == "stdio":
        mcp.run(transport="stdio")
    elif chosen_transport == "http":
        h = host or settings.mcp_host
        p = port or settings.mcp_port
        logger.info(f"Servidor MCP corriendo en http://{h}:{p}")
        mcp.run(transport="http", host=h, port=p)
    else:
        raise ValueError(f"Transporte no soportado: {chosen_transport}")


if __name__ == "__main__":
    run_server()
