from dataclasses import dataclass, field
from pathlib import Path

import pymupdf


@dataclass
class PageContent:
    page_number: int
    text: str
    tables: list[list[list[str]]] = field(default_factory=list)


@dataclass
class ExtractionResult:
    pages: list[PageContent]
    text: str
    page_count: int
    text_char_count: int
    status: str
    error: str = ''
    requires_ocr: bool = False


def _table_rows(table) -> list[list[str]]:
    rows: list[list[str]] = []
    for row in table.extract():
        rows.append(['' if cell is None else str(cell).strip() for cell in row])
    return rows


def extract_pdf(path: Path, include_tables: bool = False) -> ExtractionResult:
    try:
        document = pymupdf.open(path)
    except Exception as exc:
        return ExtractionResult(
            pages=[],
            text='',
            page_count=0,
            text_char_count=0,
            status='failed',
            error=f'Could not open PDF: {exc}',
        )

    if getattr(document, 'needs_pass', False):
        document.close()
        return ExtractionResult(
            pages=[],
            text='',
            page_count=0,
            text_char_count=0,
            status='failed',
            error='PDF is password protected.',
        )

    pages: list[PageContent] = []
    try:
        for page_number, page in enumerate(document, start=1):
            text = page.get_text() or ''
            tables: list[list[list[str]]] = []
            if include_tables:
                try:
                    for table in page.find_tables().tables:
                        rows = _table_rows(table)
                        if rows:
                            tables.append(rows)
                except Exception:
                    tables = []
            pages.append(PageContent(page_number=page_number, text=text, tables=tables))
        page_count = document.page_count
    except Exception as exc:
        document.close()
        return ExtractionResult(
            pages=pages,
            text='',
            page_count=len(pages),
            text_char_count=0,
            status='failed',
            error=f'Could not extract PDF text: {exc}',
        )

    document.close()
    text = '\n\n'.join(
        f'--- Page {page.page_number} ---\n{page.text.strip()}' for page in pages
    ).strip()
    text_char_count = len(text)
    if page_count == 0:
        status = 'failed'
        error = 'PDF contains no pages.'
    elif text_char_count < 100:
        status = 'requires_ocr'
        error = 'No extractable text was found. OCR is required.'
    elif text_char_count < 500:
        status = 'partial'
        error = ''
    else:
        status = 'extracted'
        error = ''
    return ExtractionResult(
        pages=pages,
        text=text,
        page_count=page_count,
        text_char_count=text_char_count,
        status=status,
        error=error,
        requires_ocr=status == 'requires_ocr',
    )
