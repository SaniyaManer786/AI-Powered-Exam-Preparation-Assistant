from datetime import datetime, timezone

from ..config import get_settings
from ..database import get_connection
from ..question_quality import parse_marks_value, resolve_marks, validate_question_text
from .extractor import extract_questions
from .priority import classify_priority
from .similarity import normalize_question_text, similarity_score


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _context_key(context: dict) -> tuple[str, str, str, str, str]:
    return (
        context['branchId'],
        context['year'],
        context['pattern'],
        context['semester'],
        context['subject'],
    )


def _marks_fields(row) -> dict:
    keys = set(row.keys()) if hasattr(row, 'keys') else set()
    original = row['original_marks'] if 'original_marks' in keys else None
    effective = row['effective_marks'] if 'effective_marks' in keys else None
    source = (row['marks_source'] if 'marks_source' in keys else '') or ''
    legacy_marks = row.get('marks') if hasattr(row, 'get') else (row['marks'] if 'marks' in keys else None)

    # Legacy rows (pre-migration) may only have `marks` populated.
    if original is None and effective is None and not source and legacy_marks not in (None, ''):
        resolved = resolve_marks(legacy_marks)
        original = resolved.original_marks
        effective = resolved.effective_marks
        source = resolved.marks_source
    elif effective is None or int(effective or 0) <= 0:
        base = original if original is not None else legacy_marks
        resolved = resolve_marks(base)
        # Preserve an explicit positive original mark.
        if original is not None and parse_marks_value(original) is not None:
            original = int(parse_marks_value(original))
            effective = original
            source = 'actual'
        else:
            original = resolved.original_marks
            effective = resolved.effective_marks
            source = resolved.marks_source
    else:
        effective = int(effective)
        if original is not None:
            parsed_original = parse_marks_value(original)
            original = int(parsed_original) if parsed_original is not None else None
        if not source:
            source = 'actual' if (original is not None and original > 0) else 'default'

    return {
        'marks': int(effective),
        'originalMarks': original,
        'effectiveMarks': int(effective),
        'marksSource': source,
        'isDefaultMarks': source == 'default',
    }


def _row_dict(row) -> dict:
    return {key: row[key] for key in row.keys()}


def _paper_flags(row) -> tuple[str, list[str]]:
    warnings: list[str] = []
    status = row['extraction_status']
    if row['requires_ocr']:
        warnings.append('Scanned/image-based PDF detected; OCR is not run in this phase.')
        status = 'ocr_required'
    if row['extraction_status'] == 'failed':
        warnings.append(row['extraction_error'] or 'Text extraction failed for this paper.')
    return status, warnings


def _list_documents_fallback(context: dict) -> list[dict]:
    branch_id, year, pattern, _, subject = _context_key(context)
    normalized = ''.join(ch for ch in subject.lower() if ch.isalnum())
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT d.id, d.file_name, d.relative_path, d.paper_label, d.extraction_status,
                   d.extraction_error, d.requires_ocr, d.page_count, d.text_char_count,
                   d.file_hash, t.content
            FROM pyq_documents d
            LEFT JOIN pyq_document_text t ON t.pyq_document_id = d.id
            WHERE d.branch_id = ? AND d.academic_year = ? AND d.pattern = ?
              AND REPLACE(d.normalized_subject, ' ', '') = ?
            ORDER BY d.paper_label, d.file_name, d.id
            """,
            (branch_id, year, pattern, normalized),
        ).fetchall()
    documents: list[dict] = []
    seen_hashes: set[str] = set()
    for row in rows:
        doc = _row_dict(row)
        file_hash = (doc.get('file_hash') or '').strip()
        if file_hash:
            if file_hash in seen_hashes:
                continue
            seen_hashes.add(file_hash)
        documents.append(doc)
    return documents


def _empty_result(context: dict) -> dict:
    return {
        **context,
        'summary': {
            'candidatePapers': 0,
            'eligiblePapers': 0,
            'successfullyAnalysed': 0,
            'partiallyAnalysed': 0,
            'failedPapers': 0,
            'ocrRequiredPapers': 0,
            'totalQuestions': 0,
            'groupCount': 0,
            'similarityThreshold': get_settings().pyq_similarity_threshold,
        },
        'papers': [],
        'groups': [],
    }


def analyse_subject(context: dict, user_id: int) -> dict:
    documents = _list_documents_fallback(context)
    if not documents:
        return _empty_result(context)

    settings = get_settings()
    extracted: list[dict] = []
    paper_results: list[dict] = []
    successful = partial = failed = ocr_required = 0

    with get_connection() as connection:
        for document in documents:
            status, warnings = _paper_flags(document)
            question_count = 0
            uncertain_count = 0
            is_ocr = bool(document.get('requires_ocr'))
            is_failed = document.get('extraction_status') == 'failed'
            if is_ocr:
                ocr_required += 1
            if is_failed:
                failed += 1
            if is_ocr or is_failed:
                # OCR/failed papers are not eligible for question extraction.
                pass
            else:
                content = document.get('content') or ''
                questions = extract_questions(content)
                seen_keys: set[str] = set()
                for question in questions:
                    validation = validate_question_text(question.original_text)
                    if not validation.is_valid:
                        continue
                    question_key = f"{document['id']}|{question.question_key}"
                    if question_key in seen_keys:
                        continue
                    seen_keys.add(question_key)
                    resolved = resolve_marks(question.marks)
                    original_marks = resolved.original_marks
                    effective_marks = resolved.effective_marks
                    marks_source = resolved.marks_source
                    warning = question.warning
                    if marks_source == 'default':
                        default_note = 'Marks missing/invalid; default 5 applied'
                        warning = f"{warning}; {default_note}" if warning else default_note
                    connection.execute(
                        """
                        INSERT INTO pyq_questions (
                            document_id, question_key, branch_id, academic_year, pattern,
                            subject, question_number, marks, original_marks, effective_marks,
                            marks_source, is_valid, invalid_reason, original_text,
                            normalized_text, page_number, uncertain, warning, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, '', ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(question_key) DO UPDATE SET
                            marks = excluded.marks,
                            original_marks = excluded.original_marks,
                            effective_marks = excluded.effective_marks,
                            marks_source = excluded.marks_source,
                            is_valid = 1,
                            invalid_reason = '',
                            original_text = excluded.original_text,
                            normalized_text = excluded.normalized_text,
                            page_number = excluded.page_number,
                            uncertain = excluded.uncertain,
                            warning = excluded.warning
                        """,
                        (
                            document['id'], question_key, context['branchId'], context['year'],
                            context['pattern'], context['subject'], question.question_number,
                            effective_marks, original_marks, effective_marks, marks_source,
                            question.original_text, question.normalized_text,
                            question.page_number, int(question.uncertain), warning, _now(),
                        ),
                    )
                    row = connection.execute(
                        'SELECT id FROM pyq_questions WHERE document_id = ? AND question_key = ?',
                        (document['id'], question_key),
                    ).fetchone()
                    extracted.append(
                        {
                            'id': row['id'], 'documentId': document['id'],
                            'paperLabel': document.get('paper_label') or document.get('paperLabel') or document.get('file_name') or '',
                            'fileName': document.get('file_name') or document.get('fileName') or '',
                            'relativePath': document.get('relative_path') or document.get('relativePath') or '',
                            'questionNumber': question.question_number,
                            'marks': effective_marks, 'originalMarks': original_marks,
                            'effectiveMarks': effective_marks, 'marksSource': marks_source,
                            'text': question.original_text, 'normalizedText': question.normalized_text,
                            'pageNumber': question.page_number, 'uncertain': question.uncertain,
                            'warning': warning,
                        }
                    )
                question_count = len([q for q in extracted if q['documentId'] == document['id']])
                uncertain_count = len([q for q in extracted if q['documentId'] == document['id'] and (q['uncertain'] or q.get('marksSource') == 'default')])
                if question_count > 0:
                    successful += 1
                else:
                    partial += 1
                    warnings.append('No valid question-like lines were detected in this paper.')
            paper_results.append(
                {
                    'id': document['id'],
                    'paperLabel': document.get('paper_label') or document.get('paperLabel') or document.get('file_name') or '',
                    'fileName': document.get('file_name') or document.get('fileName') or '',
                    'relativePath': document.get('relative_path') or document.get('relativePath') or '',
                    'status': status,
                    'pageCount': document.get('page_count') or document.get('pageCount') or 0,
                    'questionCount': question_count, 'uncertainCount': uncertain_count,
                    'warnings': warnings,
                }
            )

    eligible = successful + partial
    groups = _build_groups(extracted, eligible, settings.pyq_similarity_threshold)
    _persist_groups(context, user_id, paper_results, groups, {
        'candidatePapers': len(documents), 'eligiblePapers': eligible,
        'successfullyAnalysed': successful, 'partiallyAnalysed': partial,
        'failedPapers': failed, 'ocrRequiredPapers': ocr_required,
        'totalQuestions': len(extracted), 'groupCount': len(groups),
        'similarityThreshold': settings.pyq_similarity_threshold,
    })
    return get_analysis_result(context, user_id) or _empty_result(context)


def _build_groups(questions: list[dict], eligible: int, threshold: float) -> list[dict]:
    clusters: list[dict] = []
    ordered = sorted(questions, key=lambda item: (item['documentId'], item['pageNumber'], item['questionNumber'], item['id']))
    for question in ordered:
        best_cluster = None
        best_score = 0.0
        if question.get('normalizedText'):
            for cluster in clusters:
                representative = cluster['representative']
                if not representative.get('normalizedText'):
                    continue
                score = similarity_score(question['normalizedText'], representative['normalizedText'])
                if score >= threshold and score > best_score:
                    best_cluster = cluster
                    best_score = score
        if best_cluster is None:
            clusters.append({'representative': question, 'questions': [question]})
        else:
            best_cluster['questions'].append(question)
    built: list[dict] = []
    for cluster in clusters:
        members = cluster['questions']
        representative = max(members, key=lambda item: (int(item.get('effectiveMarks') or 0), -int(item['id'])))
        paper_ids = {item['documentId'] for item in members}
        paper_count = len(paper_ids)
        frequency = round(paper_count / eligible * 100, 1) if eligible else 0.0
        built.append({
            'representative': representative, 'questions': members,
            'paperCount': paper_count, 'frequency': frequency,
            'priority': classify_priority(frequency),
            'marks': int(representative.get('effectiveMarks') or 0),
            'originalMarks': representative.get('originalMarks'),
            'effectiveMarks': int(representative.get('effectiveMarks') or 0),
            'marksSource': representative.get('marksSource') or 'default',
        })
    return built


def _persist_groups(context: dict, user_id: int, papers: list[dict], groups: list[dict], summary: dict) -> None:
    branch_id, year, pattern, semester, subject = _context_key(context)
    now = _now()
    with get_connection() as connection:
        connection.execute('BEGIN IMMEDIATE')
        run = connection.execute(
            """SELECT id FROM pyq_analysis_runs WHERE user_id = ? AND branch_id = ? AND academic_year = ? AND pattern = ? AND semester = ? AND subject = ?""",
            (user_id, branch_id, year, pattern, semester, subject),
        ).fetchone()
        if run:
            run_id = run['id']
            old_groups = connection.execute('SELECT id FROM pyq_question_groups WHERE run_id = ?', (run_id,)).fetchall()
            for old_group in old_groups:
                connection.execute('DELETE FROM pyq_question_group_links WHERE group_id = ?', (old_group['id'],))
            connection.execute('DELETE FROM pyq_question_groups WHERE run_id = ?', (run_id,))
            connection.execute(
                """UPDATE pyq_analysis_runs SET candidate_papers = ?, eligible_papers = ?, successfully_analysed = ?, partially_analysed = ?, failed_papers = ?, ocr_required_papers = ?, total_questions = ?, group_count = ?, similarity_threshold = ?, updated_at = ? WHERE id = ?""",
                (summary['candidatePapers'], summary['eligiblePapers'], summary['successfullyAnalysed'], summary['partiallyAnalysed'], summary['failedPapers'], summary['ocrRequiredPapers'], summary['totalQuestions'], summary['groupCount'], summary['similarityThreshold'], now, run_id),
            )
        else:
            cursor = connection.execute(
                """INSERT INTO pyq_analysis_runs (user_id, branch_id, academic_year, pattern, semester, subject, candidate_papers, eligible_papers, successfully_analysed, partially_analysed, failed_papers, ocr_required_papers, total_questions, group_count, similarity_threshold, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (user_id, branch_id, year, pattern, semester, subject, summary['candidatePapers'], summary['eligiblePapers'], summary['successfullyAnalysed'], summary['partiallyAnalysed'], summary['failedPapers'], summary['ocrRequiredPapers'], summary['totalQuestions'], summary['groupCount'], summary['similarityThreshold'], now, now),
            )
            run_id = cursor.lastrowid
        for group in groups:
            cursor = connection.execute(
                """INSERT INTO pyq_question_groups (run_id, representative_question_id, normalized_text, frequency, paper_count, priority, marks, original_marks, effective_marks, marks_source, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (run_id, group['representative']['id'], group['representative']['normalizedText'], group['frequency'], group['paperCount'], group['priority'], group['marks'], group.get('originalMarks'), group.get('effectiveMarks'), group.get('marksSource', 'default'), now),
            )
            group_id = cursor.lastrowid
            for question in group['questions']:
                connection.execute('INSERT OR IGNORE INTO pyq_question_group_links (group_id, question_id) VALUES (?, ?)', (group_id, question['id']))


def get_analysis_result(context: dict, user_id: int) -> dict | None:
    branch_id, year, pattern, semester, subject = _context_key(context)
    with get_connection() as connection:
        run = connection.execute(
            """SELECT * FROM pyq_analysis_runs WHERE user_id = ? AND branch_id = ? AND academic_year = ? AND pattern = ? AND semester = ? AND subject = ?""",
            (user_id, branch_id, year, pattern, semester, subject),
        ).fetchone()
        if not run:
            return None
        group_rows = connection.execute(
            """
            SELECT g.*, q.original_text, q.normalized_text, q.question_number, q.marks,
                   q.page_number, q.uncertain, q.warning, d.paper_label, d.file_name,
                   d.relative_path, d.id AS document_id,
                   q.original_marks AS representative_original_marks,
                   q.effective_marks AS representative_effective_marks,
                   q.marks_source AS representative_marks_source,
                   q.is_valid AS representative_is_valid
            FROM pyq_question_groups g
            JOIN pyq_questions q ON q.id = g.representative_question_id
            JOIN pyq_documents d ON d.id = q.document_id
            WHERE g.run_id = ?
            ORDER BY g.frequency DESC, g.id ASC
            """,
            (run['id'],),
        ).fetchall()
        groups: list[dict] = []
        for group in group_rows:
            gkeys = set(group.keys())
            if 'representative_is_valid' in gkeys and group['representative_is_valid'] == 0:
                continue
            links = connection.execute(
                """
                SELECT q.id, q.original_text, q.question_number, q.marks, q.page_number,
                       q.uncertain, q.warning, q.normalized_text, d.paper_label,
                       d.file_name, d.relative_path, d.id AS document_id,
                       q.original_marks, q.effective_marks, q.marks_source, q.is_valid
                FROM pyq_question_group_links l
                JOIN pyq_questions q ON q.id = l.question_id
                JOIN pyq_documents d ON d.id = q.document_id
                WHERE l.group_id = ?
                ORDER BY d.id, q.page_number, q.question_number, q.id
                """,
                (group['id'],),
            ).fetchall()
            links = [item for item in links if not (('is_valid' in set(item.keys())) and item['is_valid'] == 0)]
            if not links:
                continue
            variations = [
                {
                    'id': item['id'], 'text': item['original_text'], 'questionNumber': item['question_number'],
                    **_marks_fields(item),
                    'pageNumber': item['page_number'], 'uncertain': bool(item['uncertain']), 'warning': item['warning'],
                    'paperLabel': item['paper_label'], 'fileName': item['file_name'],
                    'relativePath': item['relative_path'], 'documentId': item['document_id'],
                }
                for item in links
            ]
            sources = [{'documentId': item['document_id'], 'paperLabel': item['paper_label'], 'fileName': item['file_name'], 'relativePath': item['relative_path'], 'pageNumber': item['page_number'], 'questionNumber': item['question_number']} for item in links]
            class _R(dict):
                def keys(self):
                    return dict.keys(self)
            gmarks = _marks_fields(_R({
                'original_marks': group['original_marks'] if 'original_marks' in gkeys else (group['representative_original_marks'] if 'representative_original_marks' in gkeys else None),
                'effective_marks': group['effective_marks'] if 'effective_marks' in gkeys and group['effective_marks'] is not None else (group['representative_effective_marks'] if 'representative_effective_marks' in gkeys else group['marks']),
                'marks_source': group['marks_source'] if 'marks_source' in gkeys and group['marks_source'] else (group['representative_marks_source'] if 'representative_marks_source' in gkeys else ''),
                'marks': group['marks'],
            }))
            groups.append({
                'id': group['id'], 'representativeQuestion': group['original_text'], 'normalizedQuestion': group['normalized_text'],
                'frequency': group['frequency'], 'paperCount': group['paper_count'], 'priority': group['priority'],
                **gmarks,
                'questionNumber': group['question_number'], 'pageNumber': group['page_number'], 'uncertain': bool(group['uncertain']),
                'warning': group['warning'], 'sources': sources, 'variations': variations,
            })
    return {
        'branchId': branch_id, 'year': year, 'pattern': pattern, 'semester': semester, 'subject': subject,
        'summary': {
            'candidatePapers': run['candidate_papers'], 'eligiblePapers': run['eligible_papers'],
            'successfullyAnalysed': run['successfully_analysed'], 'successfullyAnalysedPapers': run['successfully_analysed'],
            'partiallyAnalysed': run['partially_analysed'], 'partiallyAnalysedPapers': run['partially_analysed'],
            'failedPapers': run['failed_papers'], 'ocrRequiredPapers': run['ocr_required_papers'],
            'totalQuestions': run['total_questions'], 'groupCount': run['group_count'], 'similarityThreshold': run['similarity_threshold'],
        },
        'groups': groups,
    }


def analyze(context: dict, user_id: int) -> dict:
    return analyse_subject(context, user_id)
