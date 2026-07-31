import logging
from pathlib import Path
from dataclasses import dataclass
from typing import Any, Callable

logger = logging.getLogger(__name__)


@dataclass
class ProcessedPDF:
    filename: str
    filepath: Path
    total_pages: int
    title: str
    docling_doc: Any  # DoclingDocument object
    markdown_content: str


def process_pdf(pdf_path: str | Path, progress_callback: Callable[[int, int], None] | None = None) -> ProcessedPDF:
    path = Path(pdf_path)
    if not path.exists():
        raise FileNotFoundError(f"No se encontró el archivo PDF: {path}")

    import pypdfium2 as pdfium
    pdf_obj = pdfium.PdfDocument(path)
    total_pages = len(pdf_obj)
    pdf_obj.close()

    logger.info(f"Iniciando procesamiento de PDF ({total_pages} páginas): {path.name}")

    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions

    pipeline_options = PdfPipelineOptions()
    pipeline_options.do_ocr = False
    pipeline_options.do_table_structure = False

    converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
        }
    )

    batch_size = 25
    combined_markdown = []
    first_doc = None

    for start in range(1, total_pages + 1, batch_size):
        end = min(start + batch_size - 1, total_pages)
        res = converter.convert(str(path), page_range=(start, end))
        
        if first_doc is None:
            first_doc = res.document
            
        combined_markdown.append(res.document.export_to_markdown())
        
        if progress_callback:
            progress_callback(end, total_pages)

    markdown_content = "\n\n".join(combined_markdown)
    title = path.stem.replace("_", " ").title()

    logger.info(f"PDF procesado exitosamente: {path.name} ({total_pages} páginas)")

    return ProcessedPDF(
        filename=path.name,
        filepath=path,
        total_pages=total_pages,
        title=title,
        docling_doc=first_doc,
        markdown_content=markdown_content,
    )
