import hashlib
import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from ..config import get_settings
from ..database import get_connection
from .extractor import extract_pdf
from .metadata import (
    YEAR_SEMESTERS,
    detect_pattern,
    first_semester_for_year,
    match_subject_name,
    normalize_subject_name,
    parse_pyq_metadata,
    parse_syllabus_metadata,
)
from .syllabus_parser import parse_syllabus_subjects

logger = logging.getLogger(__name__)

SYLLABUS_SUMMARY_DEFAULT = {
    'discovered': 0,
    'ingested': 0,
    'updated': 0,
    'skipped': 0,
    'failed': 0,
    'requires_ocr': 0,
    'unique_papers': 0,
    'duplicate_copies': 0,
    'extracted': 0,
    'partial': 0,
    'unresolved_metadata': 0,
    'pattern_missing': 0,
    'missing_source': 0,
}


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _text_hash(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8', errors='ignore')).hexdigest()


def _discover_pdf_files(root: Path) -> list[Path]:
    return sorted(
        path
        for path in root.rglob('*')
        if path.is_file() and path.suffix.lower() == '.pdf'
    )


def _source_relative_paths(root: Path) -> set[str]:
    if not root.exists():
        return set()
    return {
        str(path.relative_to(root)).replace('\\', '/')
        for path in _discover_pdf_files(root)
    }


def _document_rows(connection: sqlite3.Connection, table: str, has_subject: bool) -> list[sqlite3.Row]:
    subject_column = 'subject' if has_subject else "'' AS subject"
    return connection.execute(
        f"""
        SELECT relative_path, file_hash, extraction_status, requires_ocr,
               branch_id, academic_year, pattern, {subject_column}
        FROM {table}
        """
    ).fetchall()


def _dataset_metrics(
    rows: list[sqlite3.Row],
    source_paths: set[str] | None = None,
    has_subject: bool = False,
) -> dict:
    current_rows = (
        rows if source_paths is None else [row for row in rows if row['relative_path'] in source_paths]
    )
    unique_hashes = {row['file_hash'] for row in current_rows}
    discovered = len(source_paths) if source_paths is not None else len(current_rows)
    unresolved = sum(
        1
        for row in current_rows
        if (
            not row['branch_id']
            or row['branch_id'] == 'UNKNOWN'
            or not row['academic_year']
            or (has_subject and not row['subject'])
        )
    )
    return {
        'discovered': discovered,
        'unique_papers': len(unique_hashes),
        'duplicate_copies': max(0, len(current_rows) - len(unique_hashes)),
        'failed': sum(1 for row in current_rows if row['extraction_status'] == 'failed'),
        'requires_ocr': sum(1 for row in current_rows if row['requires_ocr']),
        'extracted': sum(1 for row in current_rows if row['extraction_status'] == 'extracted'),
        'partial': sum(1 for row in current_rows if row['extraction_status'] == 'partial'),
        'unresolved_metadata': unresolved,
        'pattern_missing': sum(1 for row in current_rows if not row['pattern']),
        'missing_source': (
            len({row['relative_path'] for row in rows} - source_paths)
            if source_paths is not None
            else 0
        ),
    }


def _summary_row(
    connection: sqlite3.Connection,
    table: str,
    has_subject: bool,
    source_paths: set[str],
) -> dict:
    rows = _document_rows(connection, table, has_subject)
    metrics = _dataset_metrics(rows, source_paths, has_subject=has_subject)
    return {
        **metrics,
        'ingested': len(rows),
        'updated': 0,
        'skipped': 0,
    }


def _has_valid_syllabus(connection: sqlite3.Connection) -> bool:
    row = connection.execute(
        "SELECT 1 FROM syllabus_documents WHERE extraction_status != 'failed' LIMIT 1"
    ).fetchone()
    return bool(row)


def get_ingestion_status() -> dict:
    settings = get_settings()
    syllabus_paths = _source_relative_paths(settings.syllabus_dir)
    pyq_paths = _source_relative_paths(settings.pyq_dir)
    with get_connection() as connection:
        syllabus = _summary_row(connection, 'syllabus_documents', False, syllabus_paths)
        pyq = _summary_row(connection, 'pyq_documents', True, pyq_paths)
        last = connection.execute(
            """
            SELECT MAX(updated_at) AS last_at FROM (
                SELECT MAX(updated_at) AS updated_at FROM syllabus_documents
                UNION ALL
                SELECT MAX(updated_at) AS updated_at FROM pyq_documents
            )
            """
        ).fetchone()
        syllabus_available = _has_valid_syllabus(connection)
        pyq_available = connection.execute("SELECT 1 FROM pyq_documents LIMIT 1").fetchone()
    return {
        'syllabus': syllabus,
        'pyq': pyq,
        'syllabusAvailable': bool(syllabus_available),
        'pyqAvailable': bool(pyq_available),
        'lastIngestedAt': last['last_at'] if last and last['last_at'] else None,
    }


def list_catalog_branches() -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT DISTINCT s.branch_id, s.branch_label
            FROM syllabus_documents d
            JOIN syllabus_subjects s ON s.syllabus_document_id = d.id
            WHERE d.extraction_status != 'failed'
            ORDER BY s.branch_label
            """
        ).fetchall()
    return [{'id': row['branch_id'], 'label': row['branch_label']} for row in rows]


def list_catalog_years(branch_id: str) -> list[str]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT DISTINCT s.academic_year
            FROM syllabus_documents d
            JOIN syllabus_subjects s ON s.syllabus_document_id = d.id
            WHERE d.extraction_status != 'failed' AND s.branch_id = ?
            """,
            (branch_id,),
        ).fetchall()
    return sorted((row['academic_year'] for row in rows), key=_year_sort_key)


def _year_sort_key(year: str) -> tuple[int, str]:
    order = {'FE': 0, 'SE': 1, 'TE': 2, 'BE': 3, 'ME': 4, 'M.TECH': 5}
    return (order.get(year, 99), year)


def list_catalog_patterns(branch_id: str, year: str) -> list[str]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT DISTINCT s.pattern
            FROM syllabus_documents d
            JOIN syllabus_subjects s ON s.syllabus_document_id = d.id
            WHERE d.extraction_status != 'failed'
              AND s.branch_id = ? AND s.academic_year = ? AND s.pattern != ''
            ORDER BY s.pattern
            """,
            (branch_id, year),
        ).fetchall()
    return [row['pattern'] for row in rows]


def list_catalog_semesters(branch_id: str, year: str, pattern: str) -> list[str]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT DISTINCT s.semester
            FROM syllabus_documents d
            JOIN syllabus_subjects s ON s.syllabus_document_id = d.id
            WHERE d.extraction_status != 'failed'
              AND s.branch_id = ? AND s.academic_year = ? AND s.pattern = ?
            """,
            (branch_id, year, pattern),
        ).fetchall()
    semesters = [row['semester'] for row in rows if row['semester']]
    if semesters:
        return sorted(semesters, key=_semester_sort_key)
    return YEAR_SEMESTERS.get(year, [])


def _semester_sort_key(value: str) -> tuple[int, str]:
    digits = ''.join(ch for ch in value if ch.isdigit())
    return (int(digits) if digits else 99, value)


def list_catalog_subjects(branch_id: str, year: str, pattern: str, semester: str) -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT s.subject_name, s.course_code, s.semester, s.normalized_subject
            FROM syllabus_documents d
            JOIN syllabus_subjects s ON s.syllabus_document_id = d.id
            WHERE d.extraction_status != 'failed'
              AND s.branch_id = ? AND s.academic_year = ? AND s.pattern = ?
            """,
            (branch_id, year, pattern),
        ).fetchall()
        pyq_rows = connection.execute(
            """
            SELECT subject, file_hash
            FROM pyq_documents
            WHERE branch_id = ? AND academic_year = ? AND pattern = ?
              AND subject != ''
            """,
            (branch_id, year, pattern),
        ).fetchall()
    catalog_names = list({row['subject_name'] for row in rows})
    source_subjects = {row['subject'] for row in pyq_rows}
    subject_mapping = {
        source: match_subject_name(source, catalog_names) for source in source_subjects
    }
    paper_hashes: dict[str, set[str]] = {}
    pyq_only_hashes: dict[str, set[str]] = {}
    for row in pyq_rows:
        matched = subject_mapping.get(row['subject'])
        if matched:
            paper_hashes.setdefault(matched, set()).add(row['file_hash'])
        else:
            pyq_only_hashes.setdefault(row['subject'], set()).add(row['file_hash'])
    subjects: dict[str, dict] = {}
    for row in rows:
        if row['semester'] != semester:
            continue
        key = row['normalized_subject']
        existing = subjects.get(key)
        papers = len(paper_hashes.get(row['subject_name'], set()))
        if existing:
            if row['semester'] not in existing['semesters']:
                existing['semesters'].append(row['semester'])
            if not existing['courseCode'] and row['course_code']:
                existing['courseCode'] = row['course_code']
            existing['papers'] = max(existing['papers'], papers)
            continue
        subjects[key] = {
            'name': row['subject_name'],
            'papers': papers,
            'semesters': [row['semester']],
            'courseCode': row['course_code'] or '',
            'source': 'syllabus',
            'hasSyllabus': True,
            'sourceSubject': '',
        }
    for source, hashes in pyq_only_hashes.items():
        subjects[f'pyq:{normalize_subject_name(source)}'] = {
            'name': source,
            'papers': len(hashes),
            'semesters': [],
            'courseCode': '',
            'source': 'pyq',
            'hasSyllabus': False,
            'sourceSubject': source,
        }
    return sorted(
        subjects.values(), key=lambda item: (not item['hasSyllabus'], item['name'].lower())
    )


def list_subject_documents(
    branch_id: str, year: str, pattern: str, subject: str
) -> list[dict]:
    with get_connection() as connection:
        syllabus_names = [
            row['subject_name']
            for row in connection.execute(
                """
                SELECT DISTINCT s.subject_name
                FROM syllabus_documents d
                JOIN syllabus_subjects s ON s.syllabus_document_id = d.id
                WHERE d.extraction_status != 'failed'
                  AND s.branch_id = ? AND s.academic_year = ? AND s.pattern = ?
                """,
                (branch_id, year, pattern),
            ).fetchall()
        ]
        source_subjects = {
            row['subject']
            for row in connection.execute(
                """
                SELECT DISTINCT subject FROM pyq_documents
                WHERE branch_id = ? AND academic_year = ? AND pattern = ?
                  AND subject != ''
                """,
                (branch_id, year, pattern),
            ).fetchall()
        }
    resolved = match_subject_name(subject, syllabus_names)
    if resolved:
        sources = {
            source
            for source in source_subjects
            if match_subject_name(source, syllabus_names) == resolved
        }
    else:
        sources = {subject} if subject in source_subjects else set()
    if not sources:
        return []
    placeholders = ', '.join('?' for _ in sources)
    with get_connection() as connection:
        rows = connection.execute(
            f"""
            SELECT id, file_name, relative_path, paper_label, subject, file_hash,
                   page_count, text_char_count, extraction_status, requires_ocr
            FROM pyq_documents
            WHERE branch_id = ? AND academic_year = ? AND pattern = ?
              AND subject IN ({placeholders})
            ORDER BY paper_label, file_name
            """,
            (branch_id, year, pattern, *sorted(sources)),
        ).fetchall()
    documents: list[dict] = []
    seen_hashes: set[str] = set()
    for row in rows:
        if row['file_hash'] in seen_hashes:
            continue
        seen_hashes.add(row['file_hash'])
        documents.append(
            {
                'id': row['id'],
                'fileName': row['file_name'],
                'relativePath': row['relative_path'],
                'paperLabel': row['paper_label'],
                'sourceSubject': row['subject'],
                'fileHash': row['file_hash'],
                'pageCount': row['page_count'],
                'textCharCount': row['text_char_count'],
                'extractionStatus': row['extraction_status'],
                'requiresOcr': bool(row['requires_ocr']),
            }
        )
    return documents


def get_catalog_reconciliation() -> dict:
    with get_connection() as connection:
        syllabus_rows = connection.execute(
            """
            SELECT DISTINCT branch_id, academic_year, pattern, subject_name
            FROM syllabus_subjects
            """
        ).fetchall()
        pyq_rows = connection.execute(
            """
            SELECT branch_id, academic_year, pattern, subject, file_hash
            FROM pyq_documents
            """
        ).fetchall()

    catalog_names: dict[tuple[str, str, str], set[str]] = {}
    for row in syllabus_rows:
        key = (row['branch_id'], row['academic_year'], row['pattern'])
        catalog_names.setdefault(key, set()).add(row['subject_name'])
    catalog_groups = set(catalog_names)

    mapping_cache: dict[tuple[str, str, str, str], str | None] = {}

    def resolve(key: tuple[str, str, str], source: str) -> str | None:
        cache_key = (*key, source)
        if cache_key not in mapping_cache:
            mapping_cache[cache_key] = match_subject_name(
                source, sorted(catalog_names.get(key, set()))
            )
        return mapping_cache[cache_key]

    in_catalog_rows = 0
    matched_rows = 0
    pyq_only_rows = 0
    pyq_only_subjects: set[tuple[str, str, str, str]] = set()
    in_catalog_pyq_groups: set[tuple[str, str, str]] = set()
    outside_rows = 0
    outside_hashes: set[str] = set()
    outside_groups: set[tuple[str, str, str]] = set()
    all_hashes: set[str] = set()
    in_catalog_hash_set: set[str] = set()
    matched_hash_set: set[str] = set()
    pyq_only_hash_set: set[str] = set()

    for row in pyq_rows:
        key = (row['branch_id'], row['academic_year'], row['pattern'])
        all_hashes.add(row['file_hash'])
        if key not in catalog_groups:
            outside_rows += 1
            outside_hashes.add(row['file_hash'])
            outside_groups.add(key)
            continue
        in_catalog_pyq_groups.add(key)
        in_catalog_rows += 1
        in_catalog_hash_set.add(row['file_hash'])
        if resolve(key, row['subject']):
            matched_rows += 1
            matched_hash_set.add(row['file_hash'])
        else:
            pyq_only_rows += 1
            pyq_only_hash_set.add(row['file_hash'])
            pyq_only_subjects.add((*key, row['subject']))

    in_catalog_hashes = len(in_catalog_hash_set)
    matched_hashes = len(matched_hash_set)
    pyq_only_hashes = len(pyq_only_hash_set)
    outside_unique = len(outside_hashes)

    return {
        'sourcePyqPdfs': len(pyq_rows),
        'uniquePyqPapers': len(all_hashes),
        'duplicateCopies': max(0, len(pyq_rows) - len(all_hashes)),
        'catalogGroupCount': len(catalog_groups),
        'inCatalog': {
            'rows': in_catalog_rows,
            'uniquePapers': in_catalog_hashes,
            'matchedRows': matched_rows,
            'matchedUniquePapers': matched_hashes,
            'pyqOnlyRows': pyq_only_rows,
            'pyqOnlyUniquePapers': pyq_only_hashes,
            'pyqOnlySubjectCount': len(pyq_only_subjects),
            'groupCount': len(in_catalog_pyq_groups),
        },
        'outsideCatalog': {
            'rows': outside_rows,
            'uniquePapers': outside_unique,
            'groupCount': len(outside_groups),
        },
    }



def ingest_syllabus(force: bool = False) -> dict:
    settings = get_settings()
    root = settings.syllabus_dir
    summary = dict(SYLLABUS_SUMMARY_DEFAULT)
    if not root.exists():
        logger.warning('Syllabus directory not found: %s', root)
        return summary

    files = _discover_pdf_files(root)
    source_relative_paths = {
        str(path.relative_to(root)).replace('\\', '/') for path in files
    }
    summary['discovered'] = len(files)
    now = _utcnow()

    with get_connection() as connection:
        for path in files:
            relative_path = str(path.relative_to(root)).replace('\\', '/')
            metadata = parse_syllabus_metadata(path, root)
            file_hash = _file_hash(path)
            file_size = path.stat().st_size
            existing = connection.execute(
                'SELECT id, file_hash FROM syllabus_documents WHERE relative_path = ?',
                (relative_path,),
            ).fetchone()

            if existing and existing['file_hash'] == file_hash and not force:
                summary['skipped'] += 1
                continue

            extraction = extract_pdf(path, include_tables=False)
            subjects = []
            if extraction.status != 'failed':
                subjects = parse_syllabus_subjects(extraction.pages, metadata.academic_year)
            if extraction.status in ('extracted', 'partial') and len(subjects) < 3:
                table_extraction = extract_pdf(path, include_tables=True)
                table_subjects = parse_syllabus_subjects(
                    table_extraction.pages, metadata.academic_year
                )
                if len(table_subjects) > len(subjects):
                    extraction = table_extraction
                    subjects = table_subjects
            status = extraction.status
            error = extraction.error
            if status != 'failed' and not subjects:
                status = 'failed'
                error = 'No syllabus subjects could be extracted.'
            pattern = metadata.pattern or detect_pattern(extraction.text) or ''

            values = (
                str(path.resolve()),
                relative_path,
                path.name,
                file_hash,
                file_size,
                metadata.branch_id,
                metadata.branch_label,
                metadata.academic_year,
                pattern,
                metadata.semester_scope,
                extraction.page_count,
                extraction.text_char_count,
                len(subjects),
                status,
                error,
                1 if extraction.requires_ocr else 0,
                now,
                now,
            )
            if existing:
                doc_id = int(existing['id'])
                connection.execute(
                    """
                    UPDATE syllabus_documents
                    SET source_path=?, relative_path=?, file_name=?, file_hash=?, file_size=?,
                        branch_id=?, branch_label=?, academic_year=?, pattern=?, semester_scope=?,
                        page_count=?, text_char_count=?, subject_count=?, extraction_status=?,
                        extraction_error=?, requires_ocr=?, ingested_at=COALESCE(ingested_at, ?),
                        updated_at=?
                    WHERE id=?
                    """,
                    (*values[:17], values[17], doc_id),
                )
                connection.execute(
                    'DELETE FROM syllabus_subjects WHERE syllabus_document_id = ?', (doc_id,)
                )
                connection.execute(
                    'DELETE FROM syllabus_document_text WHERE syllabus_document_id = ?',
                    (doc_id,),
                )
                summary['updated'] += 1
            else:
                cursor = connection.execute(
                    """
                    INSERT INTO syllabus_documents (
                        source_path, relative_path, file_name, file_hash, file_size,
                        branch_id, branch_label, academic_year, pattern, semester_scope,
                        page_count, text_char_count, subject_count, extraction_status,
                        extraction_error, requires_ocr, ingested_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    values,
                )
                doc_id = int(cursor.lastrowid)
                summary['ingested'] += 1

            if extraction.text:
                connection.execute(
                    """
                    INSERT INTO syllabus_document_text (syllabus_document_id, content, content_hash)
                    VALUES (?, ?, ?)
                    """,
                    (doc_id, extraction.text, _text_hash(extraction.text)),
                )

            for subject in subjects:
                connection.execute(
                    """
                    INSERT OR IGNORE INTO syllabus_subjects (
                        syllabus_document_id, branch_id, branch_label, academic_year, pattern,
                        semester, course_code, subject_name, normalized_subject, source, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        doc_id,
                        metadata.branch_id,
                        metadata.branch_label,
                        metadata.academic_year,
                        pattern,
                        subject.semester or first_semester_for_year(metadata.academic_year),
                        subject.course_code,
                        subject.name,
                        normalize_subject_name(subject.name),
                        subject.source,
                        now,
                    ),
                )

            if extraction.requires_ocr:
                summary['requires_ocr'] += 1
            if status == 'failed':
                summary['failed'] += 1

        summary.update(
            _dataset_metrics(
                _document_rows(connection, 'syllabus_documents', False),
                source_relative_paths,
            )
        )

    return summary


def ingest_pyq(force: bool = False) -> dict:
    settings = get_settings()
    root = settings.pyq_dir
    summary = dict(SYLLABUS_SUMMARY_DEFAULT)
    if not root.exists():
        logger.warning('PYQ directory not found: %s', root)
        return summary

    files = _discover_pdf_files(root)
    source_relative_paths = {
        str(path.relative_to(root)).replace('\\', '/') for path in files
    }
    summary['discovered'] = len(files)
    now = _utcnow()

    with get_connection() as connection:
        for path in files:
            relative_path = str(path.relative_to(root)).replace('\\', '/')
            metadata = parse_pyq_metadata(path, root)
            file_hash = _file_hash(path)
            file_size = path.stat().st_size
            existing = connection.execute(
                'SELECT id, file_hash, relative_path FROM pyq_documents WHERE relative_path = ?',
                (relative_path,),
            ).fetchone()
            relocated = False
            if not existing:
                hash_rows = connection.execute(
                    'SELECT id, file_hash, relative_path FROM pyq_documents WHERE file_hash = ?',
                    (file_hash,),
                ).fetchall()
                missing_rows = [
                    row for row in hash_rows
                    if row['relative_path'] not in source_relative_paths
                ]
                if len(hash_rows) == 1 and len(missing_rows) == 1:
                    existing = missing_rows[0]
                    relocated = True

            if existing and existing['file_hash'] == file_hash and not force and not relocated:
                summary['skipped'] += 1
                continue

            extraction = extract_pdf(path, include_tables=False)
            status = extraction.status
            error = extraction.error
            if not metadata.subject:
                status = 'failed'
                error = error or 'Subject could not be inferred from PYQ folder structure.'
            pattern = metadata.pattern or detect_pattern(extraction.text) or ''

            values = (
                str(path.resolve()),
                relative_path,
                path.name,
                file_hash,
                file_size,
                metadata.branch_id,
                metadata.branch_label,
                metadata.academic_year,
                pattern,
                metadata.subject,
                metadata.normalized_subject,
                metadata.paper_label,
                extraction.page_count,
                extraction.text_char_count,
                status,
                error,
                1 if extraction.requires_ocr else 0,
                now,
                now,
            )
            if existing:
                doc_id = int(existing['id'])
                connection.execute(
                    """
                    UPDATE pyq_documents
                    SET source_path=?, relative_path=?, file_name=?, file_hash=?, file_size=?,
                        branch_id=?, branch_label=?, academic_year=?, pattern=?, subject=?,
                        normalized_subject=?, paper_label=?, page_count=?, text_char_count=?,
                        extraction_status=?, extraction_error=?, requires_ocr=?,
                        ingested_at=COALESCE(ingested_at, ?), updated_at=?
                    WHERE id=?
                    """,
                    (*values[:18], values[18], doc_id),
                )
                connection.execute(
                    'DELETE FROM pyq_document_text WHERE pyq_document_id = ?', (doc_id,)
                )
                summary['updated'] += 1
            else:
                cursor = connection.execute(
                    """
                    INSERT INTO pyq_documents (
                        source_path, relative_path, file_name, file_hash, file_size,
                        branch_id, branch_label, academic_year, pattern, subject,
                        normalized_subject, paper_label, page_count, text_char_count,
                        extraction_status, extraction_error, requires_ocr, ingested_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    values,
                )
                doc_id = int(cursor.lastrowid)
                summary['ingested'] += 1

            if extraction.text:
                connection.execute(
                    """
                    INSERT INTO pyq_document_text (pyq_document_id, content, content_hash)
                    VALUES (?, ?, ?)
                    """,
                    (doc_id, extraction.text, _text_hash(extraction.text)),
                )

            if extraction.requires_ocr:
                summary['requires_ocr'] += 1
            if status == 'failed':
                summary['failed'] += 1

        summary.update(
            _dataset_metrics(
                _document_rows(connection, 'pyq_documents', True),
                source_relative_paths,
                has_subject=True,
            )
        )

    return summary


def ingest_all(force: bool = False) -> dict:
    return {
        'syllabus': ingest_syllabus(force=force),
        'pyq': ingest_pyq(force=force),
    }
