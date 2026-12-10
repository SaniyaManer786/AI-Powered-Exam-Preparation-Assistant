import gc
import hashlib
import json
import logging
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from ..config import ROOT_DIR, get_settings
from ..database import get_connection
from ..pyq_analysis.service import get_analysis_result
from ..rag.config import RAG_ASSETS_ROOT, SubjectScope
from ..rag.service import retrieve
from ..section_b.ollama_client import (
    OllamaError,
    ensure_model_available,
    generate_json,
)
from ..section_b.service import get_results as get_section_b_results
from ..question_quality import resolve_marks, validate_question_text
from .provider_client import ProviderError, ProviderResponse, generate_json_with_fallback

logger = logging.getLogger(__name__)

_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='answer-generation')
_active_runs: set[tuple] = set()
_active_items: set[int] = set()
_jobs_lock = threading.Lock()

RUN_ACTIVE_STATUSES = {'queued', 'generating'}
ITEM_ACTIVE_STATUSES = {'queued', 'generating'}
SUPPORTED_SEMESTERS = {'sem-7', 'sem 7', 'semester 7', '7'}


class AnswerGenerationError(RuntimeError):
    pass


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


def _run_key(context: dict, user_id: int) -> tuple:
    return (user_id, *_context_key(context))


def _normalize_subject(value: str) -> str:
    return re.sub(r'[^a-z0-9]+', ' ', value.lower()).strip()


def _rag_scope(context: dict) -> SubjectScope:
    subject = _normalize_subject(context['subject'])
    if (
        context['branchId'].upper() != 'IT'
        or context['year'].upper() != 'BE'
        or _normalize_subject(context['semester']) not in SUPPORTED_SEMESTERS
        or subject != 'deep learning'
    ):
        raise AnswerGenerationError(
            'Answer generation currently supports IT / BE / Semester 7 / Deep Learning only.'
        )
    return SubjectScope()


def _marks_payload(source: dict) -> dict:
    original = source.get('originalMarks')
    effective = source.get('effectiveMarks')
    marks_source = source.get('marksSource') or ''
    if effective is None:
        resolved = resolve_marks(original if original is not None else source.get('marks'))
        original = resolved.original_marks
        effective = resolved.effective_marks
        marks_source = resolved.marks_source
    else:
        effective = int(effective)
        if original is not None:
            original = int(original)
        if not marks_source:
            marks_source = 'actual' if (original is not None and original > 0) else 'default'
    return {
        'marks': int(effective),
        'originalMarks': original,
        'effectiveMarks': int(effective),
        'marksSource': marks_source,
        'isDefaultMarks': marks_source == 'default',
    }


def _question_maps(context: dict, user_id: int) -> tuple[dict[str, dict], dict[str, dict]]:
    section_a: dict[str, dict] = {}
    analysis = get_analysis_result(context, user_id)
    if analysis:
        for group in analysis.get('groups', []):
            question_id = f"A-{group['id']}"
            text = (group.get('representativeQuestion') or '').strip()
            validation = validate_question_text(text)
            if not validation.is_valid:
                continue
            marks = _marks_payload(group)
            section_a[question_id] = {
                'id': question_id,
                'section': 'A',
                'sourceQuestionId': int(group['id']),
                'text': text,
                **marks,
                'priority': group.get('priority') or '',
                'unitNumber': '',
                'topicName': '',
            }

    section_b: dict[str, dict] = {}
    result = get_section_b_results(context, user_id)
    if result:
        for question in result.get('questions', []):
            question_id = f"B-{question['id']}"
            text = (question.get('text') or '').strip()
            validation = validate_question_text(text)
            if not validation.is_valid:
                continue
            marks = _marks_payload(question)
            section_b[question_id] = {
                'id': question_id,
                'section': 'B',
                'sourceQuestionId': int(question['id']),
                'text': text,
                **marks,
                'priority': question.get('priority') or '',
                'unitNumber': question.get('unitNumber') or '',
                'topicName': question.get('topicName') or '',
            }
    return section_a, section_b


def list_questions(context: dict, user_id: int) -> dict:
    _rag_scope(context)
    section_a, section_b = _question_maps(context, user_id)
    questions = [*section_a.values(), *section_b.values()]
    return {
        **context,
        'questions': questions,
    }


def _question_from_selection_row(row) -> dict:
    return {
        'id': row['question_key'],
        'section': row['section'],
        'sourceQuestionId': row['source_question_id'],
        'text': row['question_text'],
        'marks': row['marks'],
        'originalMarks': row['original_marks'],
        'effectiveMarks': row['effective_marks'],
        'marksSource': row['marks_source'],
        'isDefaultMarks': row['marks_source'] == 'default',
        'priority': row['priority'],
        'unitNumber': row['unit_number'],
        'topicName': row['topic_name'],
    }


def _saved_selection_questions(
    context: dict, user_id: int, question_ids: list[str]
) -> dict[str, dict]:
    if not question_ids:
        return {}
    branch_id, year, pattern, semester, subject = _context_key(context)
    placeholders = ', '.join('?' for _ in question_ids)
    with get_connection() as connection:
        rows = connection.execute(
            f"""
            SELECT * FROM question_selections
            WHERE user_id = ? AND branch_id = ? AND academic_year = ?
              AND pattern = ? AND semester = ? AND subject = ?
              AND question_key IN ({placeholders})
            """,
            (user_id, branch_id, year, pattern, semester, subject, *question_ids),
        ).fetchall()
    return {row['question_key']: _question_from_selection_row(row) for row in rows}


def _source_questions_for_ids(
    context: dict, user_id: int, question_ids: list[str]
) -> dict[str, dict]:
    """Resolve only the requested IDs from source tables (unpersisted selections)."""
    branch_id, year, pattern, semester, subject = _context_key(context)
    found: dict[str, dict] = {}
    section_a_ids = [
        int(question_id[2:])
        for question_id in question_ids
        if question_id.startswith('A-') and question_id[2:].isdigit()
    ]
    section_b_ids = [
        int(question_id[2:])
        for question_id in question_ids
        if question_id.startswith('B-') and question_id[2:].isdigit()
    ]

    with get_connection() as connection:
        if section_a_ids:
            placeholders = ', '.join('?' for _ in section_a_ids)
            rows = connection.execute(
                f"""
                SELECT g.id, g.priority, g.marks,
                       g.original_marks AS group_original_marks,
                       g.effective_marks AS group_effective_marks,
                       g.marks_source AS group_marks_source,
                       q.original_text,
                       q.original_marks AS question_original_marks,
                       q.effective_marks AS question_effective_marks,
                       q.marks_source AS question_marks_source
                FROM pyq_question_groups g
                JOIN pyq_analysis_runs r ON r.id = g.run_id
                JOIN pyq_questions q ON q.id = g.representative_question_id
                WHERE r.user_id = ? AND r.branch_id = ? AND r.academic_year = ?
                  AND r.pattern = ? AND r.semester = ? AND r.subject = ?
                  AND g.id IN ({placeholders}) AND q.is_valid != 0
                """,
                (user_id, branch_id, year, pattern, semester, subject, *section_a_ids),
            ).fetchall()
            for row in rows:
                original = row['group_original_marks']
                if original is None:
                    original = row['question_original_marks']
                effective = row['group_effective_marks']
                if effective is None:
                    effective = row['question_effective_marks']
                marks_source = row['group_marks_source'] or row['question_marks_source'] or ''
                question_id = f"A-{row['id']}"
                found[question_id] = {
                    'id': question_id,
                    'section': 'A',
                    'sourceQuestionId': int(row['id']),
                    'text': (row['original_text'] or '').strip(),
                    'marks': row['marks'],
                    'originalMarks': original,
                    'effectiveMarks': effective,
                    'marksSource': marks_source,
                    'isDefaultMarks': marks_source == 'default',
                    'priority': row['priority'] or '',
                    'unitNumber': '',
                    'topicName': '',
                }

        if section_b_ids:
            placeholders = ', '.join('?' for _ in section_b_ids)
            rows = connection.execute(
                f"""
                SELECT q.* FROM section_b_questions q
                JOIN section_b_runs r ON r.id = q.run_id
                WHERE r.user_id = ? AND r.branch_id = ? AND r.academic_year = ?
                  AND r.pattern = ? AND r.semester = ? AND r.subject = ?
                  AND r.status = 'completed' AND q.id IN ({placeholders})
                """,
                (user_id, branch_id, year, pattern, semester, subject, *section_b_ids),
            ).fetchall()
            for row in rows:
                question_id = f"B-{row['id']}"
                effective = row['effective_marks']
                marks_source = row['marks_source'] or ''
                found[question_id] = {
                    'id': question_id,
                    'section': 'B',
                    'sourceQuestionId': int(row['id']),
                    'text': (row['question_text'] or '').strip(),
                    'marks': row['marks'],
                    'originalMarks': row['original_marks'],
                    'effectiveMarks': effective,
                    'marksSource': marks_source,
                    'isDefaultMarks': marks_source == 'default',
                    'priority': row['priority'] or '',
                    'unitNumber': row['unit_number'] or '',
                    'topicName': row['topic_name'] or '',
                }
    return found


def _selected_questions(
    context: dict, user_id: int, question_ids: list[str]
) -> list[dict]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw_id in question_ids:
        question_id = str(raw_id).strip().upper()
        if not question_id or question_id in seen:
            continue
        seen.add(question_id)
        cleaned.append(question_id)
    if not cleaned:
        raise AnswerGenerationError('Select at least one question before generating answers.')

    settings = get_settings()
    if len(cleaned) > settings.answer_max_questions:
        raise AnswerGenerationError(
            f'Select at most {settings.answer_max_questions} questions in one generation run.'
        )

    available = _saved_selection_questions(context, user_id, cleaned)
    unresolved = [question_id for question_id in cleaned if question_id not in available]
    if unresolved:
        available.update(_source_questions_for_ids(context, user_id, unresolved))

    selected: list[dict] = []
    missing: list[str] = []
    invalid: list[str] = []
    for question_id in cleaned:
        question = available.get(question_id)
        if question is None:
            missing.append(question_id)
            continue
        validation = validate_question_text(question.get('text') or '')
        if not validation.is_valid:
            invalid.append(f"{question_id}: {validation.reason}")
            continue
        marks = _marks_payload(question)
        if marks['effectiveMarks'] <= 0:
            # Safety net; should not happen for valid questions.
            marks = {**marks, 'marks': 5, 'effectiveMarks': 5, 'marksSource': 'default', 'isDefaultMarks': True, 'originalMarks': marks.get('originalMarks')}
        selected.append({**question, **marks})
    # Invalid/missing selections are dropped so one stale or invalid ID does not block valid questions.
    if not selected:
        details = []
        if invalid:
            details.append('invalid: ' + '; '.join(invalid))
        if missing:
            details.append('not available: ' + ', '.join(missing))
        suffix = f" ({' | '.join(details)})" if details else ''
        raise AnswerGenerationError(
            'Selected questions are not available for answer generation.' + suffix
        )
    return selected


def _selection_signature(questions: list[dict]) -> str:
    value = '|'.join(
        sorted(
            f"{question['id']}:{question.get('effectiveMarks', question.get('marks', 0))}:{question.get('marksSource', '')}"
            for question in questions
        )
    )
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def _get_run(context: dict, user_id: int):
    branch_id, year, pattern, semester, subject = _context_key(context)
    with get_connection() as connection:
        return connection.execute(
            """
            SELECT * FROM answer_generation_runs
            WHERE user_id = ? AND branch_id = ? AND academic_year = ?
              AND pattern = ? AND semester = ? AND subject = ?
            """,
            (user_id, branch_id, year, pattern, semester, subject),
        ).fetchone()


def _update_run(run_id: int, **values) -> None:
    allowed = {
        'status',
        'stage',
        'model',
        'selection_signature',
        'selected_count',
        'completed_count',
        'failed_count',
        'error',
    }
    fields = {key: value for key, value in values.items() if key in allowed}
    if not fields:
        return
    assignments = ', '.join(f'{key} = ?' for key in fields)
    with get_connection() as connection:
        connection.execute(
            f'UPDATE answer_generation_runs SET {assignments}, updated_at = ? WHERE id = ?',
            (*fields.values(), _now(), run_id),
        )


def _reset_run(
    context: dict,
    user_id: int,
    questions: list[dict],
    *,
    signature: str,
    status: str,
    stage: str,
    model: str,
    error: str = '',
) -> int:
    branch_id, year, pattern, semester, subject = _context_key(context)
    now = _now()
    with get_connection() as connection:
        run = connection.execute(
            """
            SELECT id FROM answer_generation_runs
            WHERE user_id = ? AND branch_id = ? AND academic_year = ?
              AND pattern = ? AND semester = ? AND subject = ?
            """,
            (user_id, branch_id, year, pattern, semester, subject),
        ).fetchone()
        if run:
            run_id = run['id']
            connection.execute(
                'DELETE FROM answer_generation_items WHERE run_id = ?', (run_id,)
            )
            connection.execute(
                """
                UPDATE answer_generation_runs SET status = ?, stage = ?, model = ?,
                    selection_signature = ?, selected_count = ?, completed_count = 0,
                    failed_count = 0, error = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    status,
                    stage,
                    model,
                    signature,
                    len(questions),
                    error,
                    now,
                    run_id,
                ),
            )
        else:
            cursor = connection.execute(
                """
                INSERT INTO answer_generation_runs (
                    user_id, branch_id, academic_year, pattern, semester, subject,
                    status, stage, model, selection_signature, selected_count,
                    completed_count, failed_count, error, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?, ?)
                """,
                (
                    user_id,
                    branch_id,
                    year,
                    pattern,
                    semester,
                    subject,
                    status,
                    stage,
                    model,
                    signature,
                    len(questions),
                    error,
                    now,
                    now,
                ),
            )
            run_id = cursor.lastrowid

        for question in questions:
            connection.execute(
                """
                INSERT INTO answer_generation_items (
                    run_id, question_key, section, source_question_id,
                    question_text, marks, original_marks, effective_marks, marks_source,
                    status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'queued', ?, ?)
                """,
                (
                    run_id,
                    question['id'],
                    question['section'],
                    question['sourceQuestionId'],
                    question['text'],
                    question.get('effectiveMarks', question.get('marks', 0)),
                    question.get('originalMarks'),
                    question.get('effectiveMarks', question.get('marks', 0)),
                    question.get('marksSource', 'default'),
                    now,
                    now,
                ),
            )
        return run_id


def _default_model_name() -> str:
    settings = get_settings()
    if settings.answer_provider == "gemini":
        return settings.gemini_model
    return settings.ollama_model


def _has_provider_credentials(settings) -> bool:
    return bool(
        settings.gemini_api_key
        or settings.groq_api_key
        or (settings.cloudflare_api_token and settings.cloudflare_account_id)
    )


def _status_from_run(run) -> dict:
    return {
        'status': run['status'],
        'stage': run['stage'],
        'model': run['model'] or _default_model_name(),
        'selectedCount': run['selected_count'],
        'completedCount': run['completed_count'],
        'failedCount': run['failed_count'],
        'error': run['error'],
        'generatedAt': run['updated_at'] if run['status'] == 'completed' else None,
    }


def get_status(context: dict, user_id: int) -> dict:
    run = _get_run(context, user_id)
    if run is None:
        return {
            'status': 'not_started',
            'stage': '',
            'model': _default_model_name(),
            'selectedCount': 0,
            'completedCount': 0,
            'failedCount': 0,
            'error': '',
            'generatedAt': None,
        }
    if run['status'] in RUN_ACTIVE_STATUSES:
        with _jobs_lock:
            active = _run_key(context, user_id) in _active_runs
        if not active:
            _update_run(
                run['id'],
                status='failed',
                stage='',
                error='Answer generation was interrupted. Please retry.',
            )
            run = _get_run(context, user_id)
    return _status_from_run(run)


def start_generation(
    context: dict, user_id: int, question_ids: list[str], force: bool = False
) -> dict:
    settings = get_settings()
    _rag_scope(context)
    questions = _selected_questions(context, user_id, question_ids)
    signature = _selection_signature(questions)
    key = _run_key(context, user_id)

    with _jobs_lock:
        already_active = key in _active_runs
    if already_active:
        return get_status(context, user_id)

    run = _get_run(context, user_id)
    same_selection = bool(run) and run['selection_signature'] == signature
    if same_selection and not force:
        if run['status'] == 'completed' and not run['failed_count']:
            return _status_from_run(run)
        if run['status'] in ('completed', 'failed') and run['failed_count']:
            return _retry_failed_answers(context, user_id, run, settings)

    # Provider setup
    if settings.answer_provider == "gemini":
        if not _has_provider_credentials(settings):
            _reset_run(
                context,
                user_id,
                questions,
                signature=signature,
                status='failed',
                stage='',
                model=settings.gemini_model,
                error='No AI answer provider is configured in backend/.env.',
            )
            return _status_from_run(_get_run(context, user_id))
        model_name = settings.gemini_model
        waiting_stage = 'Waiting for AI answer providers...'
    else:
        try:
            ensure_model_available(settings)
        except OllamaError as exc:
            _reset_run(
                context,
                user_id,
                questions,
                signature=signature,
                status='failed',
                stage='',
                model=settings.ollama_model,
                error=str(exc),
            )
            return _status_from_run(_get_run(context, user_id))
        model_name = settings.ollama_model
        waiting_stage = 'Waiting for the local Qwen model...'

    with _jobs_lock:
        already_active = key in _active_runs
        if not already_active:
            _active_runs.add(key)
    if already_active:
        return get_status(context, user_id)

    try:
        run_id = _reset_run(
            context,
            user_id,
            questions,
            signature=signature,
            status='queued',
            stage=waiting_stage,
            model=model_name,
        )
    except Exception:
        with _jobs_lock:
            _active_runs.discard(key)
        raise

    _executor.submit(_run_generation_job, run_id, dict(context), user_id)
    return _status_from_run(_get_run(context, user_id))


def _retry_failed_answers(context: dict, user_id: int, run, settings) -> dict:
    """Requeue only the failed items of an existing run instead of all items."""
    key = _run_key(context, user_id)
    if settings.answer_provider == "gemini":
        if not _has_provider_credentials(settings):
            _update_run(run['id'], status='failed', stage='', error='No AI answer provider is configured in backend/.env.')
            return _status_from_run(_get_run(context, user_id))
        retry_stage = 'Retrying failed answers with AI providers...'
        model_name = settings.gemini_model
    else:
        try:
            ensure_model_available(settings)
        except OllamaError as exc:
            _update_run(run['id'], status='failed', stage='', error=str(exc))
            return _status_from_run(_get_run(context, user_id))
        retry_stage = 'Retrying failed answers...'
        model_name = settings.ollama_model

    with _jobs_lock:
        already_active = key in _active_runs
        if not already_active:
            _active_runs.add(key)
    if already_active:
        return get_status(context, user_id)

    try:
        with get_connection() as connection:
            connection.execute(
                """
                UPDATE answer_generation_items
                SET status = 'queued', error = '', updated_at = ?
                WHERE run_id = ? AND status = 'failed'
                """,
                (_now(), run['id']),
            )
            connection.execute(
                """
                UPDATE answer_generation_runs
                SET status = 'queued', stage = ?, model = ?,
                    failed_count = 0, error = '', updated_at = ?
                WHERE id = ?
                """,
                (retry_stage, model_name, _now(), run['id']),
            )
    except Exception:
        with _jobs_lock:
            _active_runs.discard(key)
        raise

    _executor.submit(_run_generation_job, run['id'], dict(context), user_id)
    return _status_from_run(_get_run(context, user_id))


def _run_generation_job(run_id: int, context: dict, user_id: int) -> None:
    settings = get_settings()
    key = _run_key(context, user_id)
    try:
        _update_run(
            run_id,
            status='generating',
            stage='Retrieving relevant Deep Learning study material...',
        )
        with get_connection() as connection:
            items = connection.execute(
                """
                SELECT * FROM answer_generation_items
                WHERE run_id = ? AND status IN ('queued', 'generating')
                ORDER BY id
                """,
                (run_id,),
            ).fetchall()

        total = len(items)
        provider_label = 'AI providers' if settings.answer_provider == "gemini" else settings.ollama_model
        for position, item in enumerate(items, start=1):
            _update_run(
                run_id,
                stage=(
                    f'Generating answer {position}/{total} with {provider_label}...'
                ),
            )
            _generate_and_store_item(item, settings)
            counts = _counts_for_run(run_id)
            _update_run(
                run_id,
                completed_count=counts['completed'],
                failed_count=counts['failed'],
            )

        counts = _counts_for_run(run_id)
        if counts['completed'] == 0:
            err = 'No answers could be generated. Check provider/model settings and retry failed answers.'
            _update_run(
                run_id,
                status='failed',
                stage='',
                completed_count=0,
                failed_count=counts['failed'],
                error=err,
            )
        else:
            stage = 'Completed'
            if counts['failed']:
                stage = f'Completed with {counts["failed"]} failed answer(s)'
            _update_run(
                run_id,
                status='completed',
                stage=stage,
                completed_count=counts['completed'],
                failed_count=counts['failed'],
                error='',
            )
        logger.info(
            'Answer generation completed for %s: %s completed, %s failed',
            context['subject'],
            counts['completed'],
            counts['failed'],
        )
    except Exception as exc:
        _update_run(
            run_id,
            status='failed',
            stage='',
            error='Answer generation failed unexpectedly. Please retry.',
        )
        logger.exception('Unexpected answer generation failure: %s', exc)
    finally:
        with _jobs_lock:
            _active_runs.discard(key)


def _counts_for_run(run_id: int) -> dict:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT status, COUNT(*) AS count
            FROM answer_generation_items WHERE run_id = ?
            GROUP BY status
            """,
            (run_id,),
        ).fetchall()
    counts = {row['status']: row['count'] for row in rows}
    return {
        'completed': counts.get('completed', 0),
        'failed': counts.get('failed', 0),
    }


def _generate_and_store_item(item, settings) -> None:
    item_id = item['id']
    with _jobs_lock:
        _active_items.add(item_id)
    try:
        _update_item(item_id, status='generating', error='')
        keys = set(item.keys())
        effective = item['effective_marks'] if 'effective_marks' in keys and item['effective_marks'] is not None else item['marks']
        original = item['original_marks'] if 'original_marks' in keys else None
        source = item['marks_source'] if 'marks_source' in keys and item['marks_source'] else ('actual' if original else 'default')
        question = {
            'id': item['question_key'],
            'section': item['section'],
            'text': item['question_text'],
            'marks': int(effective or 0),
            'originalMarks': int(original) if original is not None else None,
            'effectiveMarks': int(effective or 0),
            'marksSource': source,
        }
        answer, sources, provider, model_name = _generate_answer(question, settings)
        _update_item(
            item_id,
            status='completed',
            answer_json=json.dumps(answer, ensure_ascii=False),
            sources_json=json.dumps(sources, ensure_ascii=False),
            edited=0,
            error='',
            model=model_name,
            provider_used=provider,
            completed_at=_now(),
        )
    except (OllamaError, AnswerGenerationError) as exc:
        _update_item(item_id, status='failed', error=str(exc))
        logger.warning('Answer generation failed for item %s: %s', item_id, exc)
    except Exception as exc:
        _update_item(
            item_id,
            status='failed',
            error='Answer generation failed unexpectedly. Please retry.',
        )
        logger.exception('Unexpected answer item failure %s: %s', item_id, exc)
    finally:
        with _jobs_lock:
            _active_items.discard(item_id)
        gc.collect()


def _update_item(item_id: int, **values) -> None:
    allowed = {
        'status',
        'answer_json',
        'sources_json',
        'edited',
        'error',
        'model',
        'provider_used',
        'completed_at',
        'question_text',
        'marks',
    }
    fields = {key: value for key, value in values.items() if key in allowed}
    if not fields:
        return
    assignments = ', '.join(f'{key} = ?' for key in fields)
    with get_connection() as connection:
        connection.execute(
            f'UPDATE answer_generation_items SET {assignments}, updated_at = ? WHERE id = ?',
            (*fields.values(), _now(), item_id),
        )


_QUESTION_ACTION_WORDS = (
    'describe', 'explain', 'discuss', 'define', 'state', 'write', 'list',
    'illustrate', 'compare', 'differentiate', 'distinguish', 'derive', 'give',
    'draw', 'sketch', 'mention', 'enumerate', 'elaborate', 'justify',
    'analyse', 'analyze', 'outline', 'summarise', 'summarize', 'show',
    'prove', 'calculate', 'find',
)

_QUESTION_REQUIREMENT_NOUNS = (
    'types', 'type', 'kinds', 'kind', 'categories', 'classification',
    'advantages', 'advantage', 'benefits', 'benefit', 'merits', 'merit',
    'disadvantages', 'disadvantage', 'limitations', 'limitation', 'drawbacks',
    'drawback', 'demerits', 'features', 'feature', 'characteristics',
    'characteristic', 'properties', 'property', 'applications', 'application',
    'uses', 'use', 'architecture', 'structure', 'working', 'process', 'steps',
    'step', 'role', 'importance', 'examples', 'example', 'diagram',
    'comparison', 'differences', 'difference', 'formula', 'derivation',
    'algorithm', 'procedure',
)

_KIND_SPECS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ('types', 'Types', ('types', 'type', 'kinds', 'kind', 'categories', 'classification', 'classify', 'classified')),
    ('advantages', 'Advantages', ('advantages', 'advantage', 'benefits', 'benefit', 'merits', 'merit', 'pros', 'strengths')),
    ('disadvantages', 'Disadvantages / limitations', ('disadvantages', 'disadvantage', 'limitations', 'limitation', 'drawbacks', 'drawback', 'demerits', 'cons', 'weaknesses')),
    ('features', 'Features / characteristics', ('features', 'feature', 'characteristics', 'characteristic', 'properties', 'property')),
    ('applications', 'Applications / uses', ('applications', 'application', 'uses', 'use', 'applied')),
    ('architecture', 'Architecture / structure', ('architecture', 'structure', 'structural', 'components', 'component', 'layers', 'layer', 'blocks', 'block')),
    ('working', 'Working / process', ('working', 'process', 'steps', 'step', 'procedure', 'mechanism', 'flow')),
    ('role', 'Role / importance', ('role', 'roles', 'function', 'functions', 'purpose', 'importance', 'significance')),
    ('comparison', 'Comparison / differences', ('difference', 'differences', 'differentiate', 'distinguish', 'compare', 'comparison', 'versus', 'vs', 'whereas', 'unlike')),
    ('derivation', 'Derivation / formula', ('derive', 'derivation', 'formula', 'formulas', 'equation', 'equations', 'mathematical')),
    ('algorithm', 'Algorithm / steps', ('algorithm', 'algorithms', 'algorithmic', 'pseudocode')),
    ('diagram', 'Diagram', ('diagram', 'diagrams', 'draw', 'sketch', 'labelled', 'labeled', 'figure')),
)

_KIND_QUERY_TERMS = {
    'definition': 'definition architecture working explanation',
    'types': 'types kinds classification explanation',
    'advantages': 'advantages benefits merits',
    'disadvantages': 'disadvantages limitations drawbacks',
    'features': 'features characteristics properties',
    'applications': 'applications uses importance',
    'architecture': 'architecture structure components layers',
    'working': 'working process steps mechanism',
    'role': 'role function importance purpose',
    'comparison': 'difference comparison versus',
    'derivation': 'derivation formula equation',
    'algorithm': 'algorithm steps procedure',
    'diagram': 'diagram architecture structure',
}

_SKIP_QUERY_KINDS = {'example'}
_MAX_RETRIEVAL_QUERIES = 6
_MAX_ANSWER_REPAIRS = 2

_ANSWER_STOPWORDS = {
    'the', 'a', 'an', 'and', 'or', 'of', 'in', 'on', 'for', 'to', 'with',
    'by', 'from', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'its',
    'their', 'it', 'this', 'that', 'these', 'those', 'as', 'at', 'into',
    'about', 'explain', 'describe', 'discuss', 'define', 'state', 'write',
    'list', 'give', 'what', 'which', 'why', 'how', 'when', 'where', 'who',
    'types', 'type', 'advantages', 'advantage', 'disadvantages',
    'disadvantage', 'features', 'feature', 'applications', 'application',
    'architecture', 'structure', 'working', 'process', 'steps', 'step',
    'diagram', 'examples', 'example', 'using', 'use', 'used', 'also', 'can',
    'could', 'should', 'would', 'may', 'might', 'will', 'shall', 'do',
    'does', 'did', 'have', 'has', 'had', 'not', 'no', 'but', 'if', 'then',
    'than', 'such', 'very', 'more', 'most', 'some', 'any', 'all', 'each',
    'other', 'between', 'among', 'both', 'either', 'neither', 'etc',
}

_INSUFFICIENCY_PATTERNS = (
    re.compile(r'\binsufficient\b', re.I),
    re.compile(
        r'\b(?:not|isn.t|aren.t|does not|do not|doesn.t|don.t)\b.{0,50}'
        r'\b(?:cover|covered|contain|include|provide|available|sufficient|discussed|present)\b'
        r'.{0,50}\b(?:context|source|sources|material|books?)\b',
        re.I,
    ),
    re.compile(
        r'\b(?:context|sources?|material|books?)\b.{0,50}'
        r'\b(?:does not|do not|doesn.t|don.t|cannot|not)\b.{0,50}'
        r'\b(?:cover|contain|include|provide|discuss|available|sufficient)\b',
        re.I,
    ),
    re.compile(r'\bno relevant\b.{0,40}\b(?:source|context|material)\b', re.I),
    re.compile(
        r'\bnot (?:covered|available|discussed|provided|present)\b.{0,50}'
        r'\b(?:in|by)\b.{0,25}\b(?:context|sources?|material|books?)\b',
        re.I,
    ),
)

_CITATION_GROUP_RE = re.compile(r'\[\s*S\s*\d+(?:\s*[,;]\s*S\s*\d+)*\s*\]', re.I)
_SENTENCE_SPLIT_RE = re.compile(r'(?<=[.!?])\s+')


def _question_without_marks(text: str) -> str:
    cleaned = re.sub(r'\[\s*\d+\s*\]', ' ', text or '')
    cleaned = re.sub(r'\(\s*\d+\s*(?:marks?|m)\s*\)', ' ', cleaned, flags=re.I)
    cleaned = re.sub(r'\b\d+\s*marks?\b', ' ', cleaned, flags=re.I)
    return re.sub(r'\s+', ' ', cleaned).strip(' -:;,')


def _split_question_segments(text: str) -> list[str]:
    action = '|'.join(re.escape(word) for word in _QUESTION_ACTION_WORDS)
    nouns = '|'.join(re.escape(word) for word in _QUESTION_REQUIREMENT_NOUNS)
    split_re = re.compile(
        rf'\s*(?:;|\bplus\b|\bas well as\b|'
        rf',\s*(?=(?:and\s+)?(?:{action}|{nouns})\b)|'
        rf'\s+and\s+(?=(?:(?:its|their|the)\s+)?(?:{action}|{nouns})\b)|'
        rf'\s*&\s*(?=(?:{action}|{nouns})\b))\s*',
        re.I,
    )
    segments = []
    for sentence in _SENTENCE_SPLIT_RE.split(text):
        for segment in split_re.split(sentence):
            cleaned = re.sub(r'\s+', ' ', segment or '').strip(' ,;:.-')
            if cleaned:
                segments.append(cleaned)
    return segments


def _clean_topic(text: str, fallback: str = '') -> str:
    cleaned = re.sub(r'\s+', ' ', text or '').strip(' ,;:.-?!')
    cleaned = re.sub(
        r'^(?:what|which|who|when|where|why|how)\s+(?:is|are|do|does|did)\s+',
        '',
        cleaned,
        flags=re.I,
    )
    cleaned = re.sub(
        r'^(?:give|write|state|list|mention|enumerate|describe|explain|discuss|'
        r'define|illustrate|compare|differentiate|distinguish|derive|draw|'
        r'sketch|show|prove|calculate|find|outline|summarise|summarize|'
        r'analyze|analyse|elaborate|justify)\b\s*',
        '',
        cleaned,
        flags=re.I,
    )
    cleaned = re.sub(r'^(?:an?\s+|the\s+)', '', cleaned, flags=re.I)
    cleaned = re.sub(r'^(?:between|among)\s+', '', cleaned, flags=re.I)
    cleaned = re.sub(r'^(?:short\s+notes?\s+on|notes?\s+on)\s+', '', cleaned, flags=re.I)
    cleaned = re.sub(
        r'^(?:types?|kinds?|categories|classification)\s+of\s+',
        '',
        cleaned,
        flags=re.I,
    )
    cleaned = re.sub(
        r'^(?:advantages?|benefits?|merits?|disadvantages?|limitations?|'
        r'drawbacks?|features?|characteristics?|applications?|uses?|role|'
        r'importance|working|architecture|structure|process|steps?|formula|'
        r'derivation|comparison|differences?)\s+(?:of|in)\s+',
        '',
        cleaned,
        flags=re.I,
    )
    cleaned = re.sub(r'^(?:its|their|the)\s+', '', cleaned, flags=re.I)
    cleaned = re.sub(
        r'\s+(?:with\s+)?(?:a\s+)?(?:neat\s+|labelled\s+|labeled\s+)?'
        r'(?:diagram|figure)\b.*$',
        '',
        cleaned,
        flags=re.I,
    )
    cleaned = re.sub(
        r'\s+(?:with|using)\s+(?:(?:a|an|suitable)\s+)?examples?\b.*$',
        '',
        cleaned,
        flags=re.I,
    )
    cleaned = re.sub(r'\s+in\s+(?:detail|brief|short)\b.*$', '', cleaned, flags=re.I)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip(' ,;:.-?!')
    words = re.findall(r'[a-z]+', cleaned.lower())
    if not cleaned or cleaned.lower() in {'it', 'its', 'their', 'this', 'these', 'them', 'the'}:
        return fallback
    if words and all(word in _QUESTION_REQUIREMENT_NOUNS for word in words) and fallback:
        return fallback
    return cleaned[:160]


def _is_requirement_only(text: str) -> bool:
    words = re.findall(r'[a-z]+', (text or '').lower())
    return bool(words) and all(word in _QUESTION_REQUIREMENT_NOUNS for word in words)


def _extract_main_topic(text: str) -> str:
    cleaned = _question_without_marks(text)
    segments = _split_question_segments(cleaned) or [cleaned]
    candidate = _clean_topic(segments[0], '')
    if candidate and not _is_requirement_only(candidate):
        return candidate
    between = re.search(r'\bbetween\s+(.+?)(?:[.?!]|$)', cleaned, re.I)
    if between:
        candidate = _clean_topic(between.group(1), '')
        if candidate:
            return candidate
    for match in re.finditer(r'\b(?:of|in|for|about)\s+([^,.;?!]+)', cleaned, re.I):
        candidate = _clean_topic(match.group(1), '')
        if candidate and not _is_requirement_only(candidate):
            return candidate
    return candidate or cleaned[:160]


def _requirement_topic(segment: str, main_topic: str) -> str:
    if re.match(r'^(?:its|their|it|they)\b', segment, re.I) or re.search(
        r'\b(?:its|their)\b', segment, re.I
    ):
        return main_topic
    for match in re.finditer(r'\b(?:of|in|for|about)\s+([^,.;?!]+)', segment, re.I):
        candidate = _clean_topic(match.group(1), '')
        if candidate and not _is_requirement_only(candidate):
            return candidate
    candidate = _clean_topic(segment, main_topic)
    if not candidate or _is_requirement_only(candidate):
        return main_topic
    return candidate


def _action_words(text: str) -> list[str]:
    lowered = text.lower()
    found = []
    for word in _QUESTION_ACTION_WORDS:
        if re.search(r'\b' + re.escape(word) + r'\b', lowered) and word not in found:
            found.append(word)
    return found


def _detect_kinds(segment: str) -> list[str]:
    lowered = segment.lower()
    kinds = []
    for kind, _label, keywords in _KIND_SPECS:
        if any(re.search(r'\b' + re.escape(word) + r'\b', lowered) for word in keywords):
            kinds.append(kind)
    has_action = any(
        re.search(r'\b' + re.escape(word) + r'\b', lowered)
        for word in _QUESTION_ACTION_WORDS
    )
    has_cue = bool(re.match(r'^(?:what|which|why|how|when|where|who)\b', lowered))
    if not kinds:
        return ['definition'] if has_action or has_cue else ['topic']
    if has_action and 'diagram' in kinds and 'definition' not in kinds:
        kinds.insert(0, 'definition')
    return kinds


def _significant_tokens(text: str) -> list[str]:
    tokens = []
    for token in re.findall(r'[a-z0-9]+', (text or '').lower()):
        if len(token) < 3 or token in _ANSWER_STOPWORDS:
            continue
        if len(token) > 4 and token.endswith('s') and not token.endswith('ss'):
            token = token[:-1]
        if token not in tokens:
            tokens.append(token)
    return tokens


def _analyze_question(question: dict) -> dict:
    text = _question_without_marks(str(question.get('text') or ''))
    segments = _split_question_segments(text) or [text]
    main_topic = _extract_main_topic(text) or re.sub(r'\s+', ' ', text)[:160]
    requirements = []
    seen = set()
    for segment in segments:
        topic = _requirement_topic(segment, main_topic)
        for kind in _detect_kinds(segment):
            if kind == 'example':
                continue
            if kind == 'definition':
                label = 'Definition / explanation'
            elif kind == 'topic':
                label = topic or segment
            else:
                label = next(
                    (spec_label for spec_kind, spec_label, _ in _KIND_SPECS if spec_kind == kind),
                    topic or segment,
                )
            key = (kind, (topic or '').lower())
            if key in seen:
                continue
            seen.add(key)
            requirement = {
                'kind': kind,
                'label': label,
                'topic': topic or main_topic,
                'segment': segment,
            }
            if kind == 'definition':
                requirement['keywords'] = []
            elif kind == 'topic':
                requirement['tokens'] = _significant_tokens(segment)
            else:
                requirement['keywords'] = list(
                    next(
                        (spec_keywords for spec_kind, _spec_label, spec_keywords in _KIND_SPECS if spec_kind == kind),
                        (),
                    )
                )
            requirements.append(requirement)
    if not any(requirement.get('kind') == 'example' for requirement in requirements):
        requirements.append(
            {
                'kind': 'example',
                'label': 'Relevant example in a final Example section',
                'topic': main_topic or text,
                'segment': '',
                'keywords': ['example', 'for example', 'e.g.'],
            }
        )
    return {
        'question_text': text,
        'main_topic': main_topic or text,
        'action_words': _action_words(text),
        'requirements': requirements,
    }


def _format_requirements(analysis: dict) -> str:
    lines = []
    for index, requirement in enumerate(analysis.get('requirements') or [], start=1):
        label = requirement.get('label') or requirement.get('kind') or 'requested part'
        if requirement.get('kind') == 'example':
            lines.append(f'{index}. {label} (must be the final section)')
        else:
            lines.append(f'{index}. {label}')
    return '\n'.join(lines) or '1. Answer the question completely'


def _build_retrieval_queries(analysis: dict, subject: str) -> list[str]:
    main_topic = analysis.get('main_topic') or analysis.get('question_text') or ''
    queries = [f"{analysis.get('question_text') or ''} {subject}".strip()]
    for requirement in analysis.get('requirements') or []:
        kind = requirement.get('kind')
        if kind in _SKIP_QUERY_KINDS:
            continue
        topic = requirement.get('topic') or main_topic
        if kind == 'topic':
            segment = requirement.get('segment') or requirement.get('label') or ''
            query = f'{topic} {segment} {subject}'
        else:
            terms = _KIND_QUERY_TERMS.get(kind, requirement.get('label') or '')
            query = f'{topic} {terms} {subject}'
        queries.append(query)
        if len(queries) >= _MAX_RETRIEVAL_QUERIES:
            break
    deduped = []
    seen = set()
    for query in queries:
        cleaned = re.sub(r'\s+', ' ', query or '').strip()
        key = cleaned.lower()
        if cleaned and key not in seen:
            seen.add(key)
            deduped.append(cleaned)
    return deduped


def _retrieve_for_question(
    scope: SubjectScope, analysis: dict, question: dict, settings
) -> list[dict]:
    queries = _build_retrieval_queries(analysis, scope.subject)
    per_query_top_k = max(2, min(int(settings.answer_context_top_k or 4), 4))
    merged: dict[str, dict] = {}
    errors = []
    for query in queries:
        retrieval = retrieve(scope, query, top_k=per_query_top_k)
        if retrieval.get('status') != 'ok' or not retrieval.get('results'):
            message = retrieval.get('message')
            if message:
                errors.append(str(message))
            continue
        for result in retrieval['results']:
            key = str(result.get('chunk_id') or '')
            if not key:
                key = (
                    f"{result.get('source_filename')}|{result.get('page_number')}|"
                    f"{str(result.get('chunk_text') or '')[:200]}"
                )
            score = float(result.get('ranking_score') or result.get('similarity') or 0.0)
            existing = merged.get(key)
            if existing is None:
                row = dict(result)
                row['_retrieval_hits'] = 1
                row['_best_score'] = score
                merged[key] = row
            else:
                hits = int(existing.get('_retrieval_hits') or 0) + 1
                if score > float(existing.get('_best_score') or 0.0):
                    existing.update(result)
                    existing['_best_score'] = score
                existing['_retrieval_hits'] = hits
    if not merged:
        message = errors[0] if errors else 'No relevant indexed source content was found.'
        raise AnswerGenerationError(
            f'Could not retrieve source context for this question. {message}'
        )
    ordered = sorted(
        merged.values(),
        key=lambda row: (
            int(row.get('_retrieval_hits') or 0),
            float(row.get('_best_score') or 0.0),
        ),
        reverse=True,
    )
    base_top_k = int(settings.answer_context_top_k or 4)
    context_limit = min(
        max(base_top_k + len(analysis.get('requirements') or []), base_top_k + 1), 8
    )
    if int(question.get('marks') or 0) >= 10:
        context_limit = min(context_limit + 1, 9)
    return _compact_results(
        ordered,
        top_k=context_limit,
        max_chars_per_chunk=settings.answer_context_max_chars,
        max_total_chars=settings.answer_context_max_total_chars,
    )


def _format_source_lines(results: list[dict]) -> str:
    lines = []
    for index, result in enumerate(results, start=1):
        page = result.get('page_number')
        page_label = f'page {page}' if page is not None else 'no page number'
        text = result.get('chunk_text') or ''
        lines.append(
            f"[S{index}] {result.get('source_filename', 'source')} | "
            f"{page_label} | {result.get('topic', '')}\n{text}"
        )
    return '\n\n'.join(lines)


def _sanitize_citations(text: str, source_count: int) -> str:
    cleaned = _clean_text(text)
    if not cleaned:
        return ''

    def replace(match: re.Match) -> str:
        numbers = [int(value) for value in re.findall(r'S\s*(\d+)', match.group(0), re.I)]
        valid = []
        for number in numbers:
            if 1 <= number <= source_count:
                label = f'S{number}'
                if label not in valid:
                    valid.append(label)
        return f"[{', '.join(valid)}]" if valid else ''

    return _clean_text(_CITATION_GROUP_RE.sub(replace, cleaned))


def _has_insufficiency_note(sentence: str) -> bool:
    return any(pattern.search(sentence or '') for pattern in _INSUFFICIENCY_PATTERNS)


def _strip_insufficiency_notes(text: str) -> str:
    cleaned = _clean_text(text)
    if not cleaned:
        return ''
    sentences = _SENTENCE_SPLIT_RE.split(cleaned)
    kept = [sentence for sentence in sentences if not _has_insufficiency_note(sentence)]
    return _clean_text(' '.join(kept))


def _sanitize_answer(answer: dict, source_count: int) -> None:
    answer['intro'] = _sanitize_citations(
        _strip_insufficiency_notes(answer.get('intro')), source_count
    )
    sections = []
    for section in answer.get('sections') or []:
        heading = _clean_text(section.get('heading'))
        points = []
        for point in section.get('points') or []:
            cleaned = _sanitize_citations(
                _strip_insufficiency_notes(point), source_count
            )
            if cleaned:
                points.append(cleaned)
        if heading and points:
            sections.append({'heading': heading, 'points': points})
    answer['sections'] = sections
    if not answer['intro']:
        fallback = _clean_text(sections[0]['points'][0]) if sections else ''
        answer['intro'] = fallback or 'The answer below explains the requested concepts.'
    answer['insufficientContext'] = False


def _normalized_words(text: str) -> str:
    return ' ' + re.sub(r'[^a-z0-9]+', ' ', (text or '').lower()).strip() + ' '


def _answer_full_text(answer: dict) -> str:
    parts = [str(answer.get('intro') or '')]
    for section in answer.get('sections') or []:
        parts.append(str(section.get('heading') or ''))
        parts.extend(str(point) for point in section.get('points') or [])
    return ' '.join(parts)


def _keyword_present(normalized_text: str, keyword: str) -> bool:
    cleaned = re.sub(r'[^a-z0-9]+', ' ', (keyword or '').lower()).strip()
    if not cleaned:
        return False
    pattern = r'\b' + re.escape(cleaned) + r'(?:s|es|ed|ing)?\b'
    return re.search(pattern, normalized_text) is not None


def _token_coverage(tokens: list[str], normalized_text: str) -> float:
    if not tokens:
        return 1.0
    hits = sum(1 for token in tokens if _keyword_present(normalized_text, token))
    return hits / len(tokens)


def _answer_issues(answer: dict, analysis: dict) -> list[str]:
    normalized = _normalized_words(_answer_full_text(answer))
    issues = []
    for requirement in analysis.get('requirements') or []:
        kind = requirement.get('kind')
        label = requirement.get('label') or kind or 'requested part'
        if kind == 'example':
            continue
        if kind == 'diagram':
            diagram = answer.get('diagram')
            code = diagram.get('code') if isinstance(diagram, dict) else ''
            if not str(code or '').strip():
                issues.append(label)
            continue
        if kind == 'definition':
            if len(_clean_text(answer.get('intro'))) < 20:
                issues.append(label)
            continue
        keywords = requirement.get('keywords') or []
        if keywords:
            if not any(_keyword_present(normalized, keyword) for keyword in keywords):
                issues.append(label)
            continue
        tokens = requirement.get('tokens') or []
        if tokens and _token_coverage(tokens, normalized) < 0.5:
            issues.append(label)
    sections = answer.get('sections') or []
    if not sections:
        issues.append('Relevant example in a final Example section')
    else:
        last_section = sections[-1]
        last_heading = _clean_text(last_section.get('heading'))
        last_points = _clean_text(' '.join(last_section.get('points') or []))
        last_text = _normalized_words(f'{last_heading} {last_points}')
        has_example_word = re.search(r'\bexamples?\b', last_text) is not None
        if not has_example_word or len(last_points) < 15:
            issues.append('Relevant example in a final Example section')
    return list(dict.fromkeys(issues))


def _generate_raw_answer(
    prompt: str, question: dict, settings, repair: bool = False
) -> ProviderResponse:
    options = _options_for_marks(
        question['marks'], settings, len(prompt), repair=repair
    )
    if settings.answer_provider == 'gemini':
        return generate_json_with_fallback(
            prompt,
            settings,
            max_tokens=max(1024, int(options['num_predict']) + 512),
            temperature=float(options['temperature']),
        )
    return ProviderResponse(
        generate_json(
            prompt,
            settings,
            options=options,
            require_complete=True,
        ),
        'Ollama (local Qwen)',
        settings.ollama_model,
    )


def _generate_validated_answer(
    question: dict,
    analysis: dict,
    source_block: str,
    settings,
    source_count: int,
) -> tuple[dict, str, str]:
    prompt = _build_prompt(question, source_block, settings, analysis)
    raw_response = _generate_raw_answer(prompt, question, settings)
    answer = _parse_answer(raw_response.text, source_count)
    answer_provider = raw_response.provider
    answer_model = raw_response.model
    _sanitize_answer(answer, source_count)
    issues = _answer_issues(answer, analysis)
    attempts = 0
    while issues and attempts < _MAX_ANSWER_REPAIRS:
        attempts += 1
        repair_prompt = _build_repair_prompt(
            question, source_block, settings, analysis, answer, issues
        )
        raw_response = _generate_raw_answer(
            repair_prompt, question, settings, repair=True
        )
        try:
            repaired = _parse_answer(raw_response.text, source_count)
        except AnswerGenerationError:
            break
        _sanitize_answer(repaired, source_count)
        repaired_issues = _answer_issues(repaired, analysis)
        if len(repaired_issues) < len(issues):
            answer = repaired
            issues = repaired_issues
            answer_provider = raw_response.provider
            answer_model = raw_response.model
        if not issues:
            break
    if issues:
        raise AnswerGenerationError(
            'The generated answer did not cover all requested parts after '
            f'{_MAX_ANSWER_REPAIRS} correction attempt(s): '
            + '; '.join(issues[:6])
            + '. Please retry.'
        )
    return answer, answer_provider, answer_model


def _friendly_provider_error(exc: ProviderError) -> str:
    message = str(exc).lower()
    if 'truncated' in message:
        return 'The generated answer was too long to complete. Please retry.'
    if exc.provider == 'multi':
        return (
            'AI answer generation is temporarily unavailable because all '
            'configured providers are busy or out of quota. Please try again later.'
        )
    if not exc.retryable:
        return (
            'AI answer generation is not configured correctly. '
            'Please contact the administrator.'
        )
    return 'The AI provider is temporarily unavailable. Please try again later.'


def _generate_answer(question: dict, settings) -> tuple[dict, list[dict], str, str]:
    scope = SubjectScope()
    analysis = _analyze_question(question)
    raw_results = _retrieve_for_question(scope, analysis, question, settings)
    source_block = _format_source_lines(raw_results)
    try:
        answer, provider, model = _generate_validated_answer(
            question, analysis, source_block, settings, len(raw_results)
        )
    except ProviderError as exc:
        raise AnswerGenerationError(_friendly_provider_error(exc)) from exc
    sources = _prepare_sources(raw_results, answer.get('usedSourceIds', []))
    answer.pop('usedSourceIds', None)
    answer['insufficientContext'] = False
    return answer, sources, provider, model


def _compact_results(
    results: list[dict],
    *,
    top_k: int,
    max_chars_per_chunk: int,
    max_total_chars: int,
) -> list[dict]:
    """Trim and de-duplicate retrieved chunks, keeping image-linked metadata."""
    compacted: list[dict] = []
    seen_ids: set[str] = set()
    seen_text: dict[str, dict] = {}
    total_chars = 0
    for result in results:
        if len(compacted) >= top_k:
            break
        chunk_id = str(result.get('chunk_id') or '')
        if chunk_id and chunk_id in seen_ids:
            continue
        text = re.sub(r'\s+', ' ', result.get('chunk_text') or '').strip()
        if not text:
            continue
        dedupe_key = text[:400].lower()
        existing = seen_text.get(dedupe_key)
        if existing is not None:
            if result.get('image_assets') and not existing.get('image_assets'):
                existing['image_assets'] = result['image_assets']
            continue
        trimmed = text[:max_chars_per_chunk]
        if compacted and total_chars + len(trimmed) > max_total_chars:
            continue
        row = dict(result)
        row['chunk_text'] = trimmed
        compacted.append(row)
        if chunk_id:
            seen_ids.add(chunk_id)
        seen_text[dedupe_key] = row
        total_chars += len(trimmed)
    return compacted or list(results[:top_k])


def _options_for_marks(
    marks: int, settings, prompt_chars: int = 0, repair: bool = False
) -> dict:
    if marks <= 3:
        num_predict = 384
        temperature = 0.2
    elif marks <= 5:
        num_predict = 512
        temperature = 0.25
    elif marks <= 7:
        num_predict = 768
        temperature = 0.3
    else:
        num_predict = 900
        temperature = 0.3
    if repair:
        num_predict = min(max(num_predict + 256, 1024), 2048)
        temperature = min(temperature, 0.25)
    return {
        'num_predict': num_predict,
        'num_ctx': settings.ollama_answer_num_ctx,
        'num_batch': settings.ollama_answer_num_batch,
        'temperature': temperature,
    }


def _build_prompt(question: dict, context: str, settings, analysis: dict) -> str:
    marks = question['marks']
    if marks <= 3:
        guidance = (
            'Write a concise 3-5 mark answer. Cover every requested part briefly '
            'with 4-6 key points in total. A diagram is optional.'
        )
    elif marks <= 6:
        guidance = (
            'Write a 5-7 mark answer with a short section for every requested part '
            'and 6-9 key points. Include a small diagram only when it genuinely clarifies the answer.'
        )
    elif marks <= 10:
        guidance = (
            'Write a detailed 8-10 mark answer with one section for every requested part '
            'and 9-14 key points. Include a labelled Mermaid diagram when the topic has a '
            'process, architecture, or flow.'
        )
    else:
        guidance = (
            'Write a comprehensive 12-15 mark answer with one section for every requested part '
            'and 12-18 key points. Include a labelled Mermaid diagram when useful.'
        )

    requirement_block = _format_requirements(analysis)
    return f"""You are an expert SPPU engineering examiner writing a complete model answer for a Deep Learning exam.

QUESTION ANALYSIS (internal plan; never output this analysis):
- Main topic: {analysis['main_topic']}
- Action words: {', '.join(analysis['action_words']) or 'not explicit'}
- Every requested part that must be answered:
{requirement_block}

RETRIEVAL AND KNOWLEDGE RULES:
1. The retrieved source context below is the PRIMARY source. Use it wherever it covers a requested part.
2. Cite only source blocks that actually appear below and that you actually use, as [S1], [S2], etc.
3. If a requested part is missing or only partly covered by the context, complete it using your own reliable, standard Deep Learning knowledge. Do not leave any requested part unanswered.
4. Never invent book names, page numbers, or citations. Never claim that supplementary model knowledge came from the retrieved books. Cite [S#] only for content taken from that source block.
5. Never write that the retrieved context is insufficient, incomplete, unavailable, or that some part cannot be answered. Do not add disclaimers. Set "insufficientContext" to false.
6. Do not copy the question back as the answer.

ANSWER STRUCTURE:
- Start with a direct introduction or definition in "intro".
- Create a separate section for EVERY requested part listed above. Headings must clearly name the part, for example "Types of Recursive Neural Networks" or "Advantages of Recursive Neural Networks".
- When the question asks for types, explicitly list and briefly explain each type. When it asks for advantages, disadvantages, features, applications, or steps, list each one explicitly.
- Do not add irrelevant sections that the question did not ask for.
- Include a valid Mermaid diagram in "diagram.code" when the question asks for a diagram or when a diagram genuinely clarifies an architecture, process, or flow. The diagram must be generated by you; never claim it is a source figure.
- The LAST section must be titled "Example" and must contain a concrete example that directly relates to this question, such as a small walkthrough, a named instance, or a short worked illustration. The example must be the final section.
- {guidance}
- Use clear exam-oriented language, precise terminology, and short bullet points.

Return JSON only. Do not return markdown fences, commentary, or text outside the JSON object.

Required JSON shape:
{{
  "intro": "direct definition or brief answer with citations only where the context was used",
  "sections": [
    {{"heading": "requested part heading", "points": ["complete exam point", "another point"]}},
    {{"heading": "Example", "points": ["concrete question-specific example"]}}
  ],
  "diagram": {{"type": "mermaid", "title": "diagram title", "code": "flowchart TD\\n  A[Input] --> B[Process]"}},
  "usedSourceIds": ["S1", "S2"],
  "insufficientContext": false
}}

Set "diagram" to null when no diagram is useful or requested.

Question section: {question['section']}
Question marks: {marks}
Question: {question['text']}

RETRIEVED SOURCE CONTEXT:
{context}
"""


def _build_repair_prompt(
    question: dict,
    context: str,
    settings,
    analysis: dict,
    answer: dict,
    issues: list[str],
) -> str:
    requirement_block = _format_requirements(analysis)
    issue_block = '\n'.join(f'- {issue}' for issue in issues) or '- Complete every requested part'
    current_answer = json.dumps(answer, ensure_ascii=False)
    return f"""You previously produced an incomplete SPPU Deep Learning exam answer. Revise it so that it fully answers the question.

ORIGINAL QUESTION:
{question['text']}
Question marks: {question['marks']}

EVERY REQUESTED PART:
{requirement_block}

MISSING OR WEAK PARTS THAT MUST BE FIXED:
{issue_block}

REVISION RULES:
- Return the COMPLETE corrected answer, not a diff, explanation, or commentary.
- Keep all correct content from the current answer and add or expand the missing parts.
- Use the retrieved context first where it is relevant. Cite [S#] only for content actually taken from that source block.
- For parts not covered by the retrieved context, use your own accurate, standard Deep Learning knowledge. Do not cite [S#] for that supplementary content and never claim it came from the retrieved books.
- Do not invent book names, page numbers, or citations.
- Remove any sentence that says the context is insufficient, incomplete, or unavailable. Do not add disclaimers. Set "insufficientContext" to false.
- For types, explicitly list and explain each type. For advantages, disadvantages, features, or applications, list each one explicitly.
- If a requested diagram is missing and relevant, add valid Mermaid code.
- The LAST section must be titled "Example" and contain a concrete example that directly relates to the question.

CURRENT ANSWER JSON:
{current_answer}

RETRIEVED SOURCE CONTEXT:
{context}

Return only the complete corrected JSON object in the same schema.
"""


def _parse_answer(raw_response: str, source_count: int) -> dict:
    text = raw_response.strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start = text.find('{')
        end = text.rfind('}')
        if start == -1 or end <= start:
            raise AnswerGenerationError('The model did not return valid JSON for the answer.')
        try:
            data = json.loads(text[start:end + 1])
        except json.JSONDecodeError as exc:
            raise AnswerGenerationError(
                'The model did not return valid JSON for the answer.'
            ) from exc

    if isinstance(data, dict) and isinstance(data.get('answer'), dict):
        data = data['answer']
    if not isinstance(data, dict):
        raise AnswerGenerationError('The model response did not contain an answer object.')

    intro = _clean_text(data.get('intro') or data.get('summary'))
    if not intro:
        raise AnswerGenerationError('The model returned an answer without an introduction.')

    raw_sections = data.get('sections')
    if not isinstance(raw_sections, list):
        raw_sections = []
    sections = []
    for raw_section in raw_sections[:8]:
        if not isinstance(raw_section, dict):
            continue
        heading = _clean_text(raw_section.get('heading'))[:200]
        points = _clean_points(raw_section.get('points'))
        if not points and raw_section.get('content'):
            points = _clean_points(
                re.split(r'(?<=[.!?])\s+|\n+', str(raw_section['content']))
            )
        if heading and points:
            sections.append({'heading': heading, 'points': points[:20]})
    if not sections:
        raise AnswerGenerationError('The model returned an answer without usable sections.')

    diagram = None
    raw_diagram = data.get('diagram') or data.get('generatedDiagram')
    if isinstance(raw_diagram, dict):
        code = str(raw_diagram.get('code') or raw_diagram.get('mermaid') or '').strip()
        title = _clean_text(raw_diagram.get('title'))[:200]
        if code:
            diagram = {
                'type': 'mermaid',
                'title': title or 'Generated diagram',
                'code': code[:6000],
            }

    used_source_ids = []
    raw_used = data.get('usedSourceIds') or data.get('used_sources')
    if isinstance(raw_used, list):
        for value in raw_used:
            match = re.search(r'(\d+)', str(value))
            if not match:
                continue
            number = int(match.group(1))
            if 1 <= number <= source_count:
                used_source_ids.append(f'S{number}')

    return {
        'intro': intro[:5000],
        'sections': sections,
        'diagram': diagram,
        'insufficientContext': bool(
            data.get('insufficientContext') or data.get('insufficient_context')
        ),
        'usedSourceIds': used_source_ids,
    }


def _clean_text(value: object) -> str:
    return re.sub(r'\s+', ' ', str(value or '')).strip()


def _clean_points(value: object) -> list[str]:
    if isinstance(value, list):
        raw_points = value
    elif isinstance(value, str):
        raw_points = value.splitlines()
    else:
        raw_points = []
    points = []
    for point in raw_points:
        cleaned = _clean_text(point)
        if cleaned:
            points.append(cleaned[:2000])
    return points


def _prepare_sources(results: list[dict], used_source_ids: list[str]) -> list[dict]:
    used = set(used_source_ids)
    sources = []
    for index, result in enumerate(results, start=1):
        images = []
        for image in result.get('image_assets') or []:
            asset_path = str(image.get('asset_path') or '').strip()
            if not asset_path:
                continue
            absolute = (ROOT_DIR / asset_path).resolve()
            try:
                absolute.relative_to(RAG_ASSETS_ROOT.resolve())
            except ValueError:
                continue
            if not absolute.is_file():
                continue
            images.append(
                {
                    'assetPath': asset_path.replace('\\', '/'),
                    'pageNumber': image.get('page_number'),
                    'width': image.get('width'),
                    'height': image.get('height'),
                    'nearbyText': _clean_text(image.get('nearby_text'))[:300],
                }
            )
        sources.append(
            {
                'chunkId': result.get('chunk_id') or '',
                'sourceType': result.get('source_type') or 'book',
                'sourceFilename': result.get('source_filename') or '',
                'sourcePath': result.get('source_path') or '',
                'topic': result.get('topic') or '',
                'pageNumber': result.get('page_number'),
                'snippet': _clean_text(result.get('chunk_text'))[:900],
                'similarity': round(float(result.get('similarity') or 0.0), 6),
                'used': f'S{index}' in used,
                'imageAssets': images,
            }
        )
    return sources


def _row_to_item(row) -> dict:
    answer = None
    if row['answer_json']:
        try:
            answer = json.loads(row['answer_json'])
        except json.JSONDecodeError:
            answer = None
    try:
        sources = json.loads(row['sources_json'] or '[]')
    except json.JSONDecodeError:
        sources = []
    effective_marks = row['effective_marks'] if row['effective_marks'] is not None else row['marks']
    marks_source = row['marks_source'] or ''
    keys = set(row.keys())
    provider = row['provider_used'] if 'provider_used' in keys else ''
    return {
        'id': row['id'],
        'questionId': row['question_key'],
        'section': row['section'],
        'sourceQuestionId': row['source_question_id'],
        'questionText': row['question_text'],
        'marks': row['marks'],
        'originalMarks': row['original_marks'],
        'effectiveMarks': effective_marks,
        'marksSource': marks_source,
        'isDefaultMarks': marks_source == 'default',
        'status': row['status'],
        'error': row['error'],
        'edited': bool(row['edited']),
        'answer': answer,
        'sources': sources if isinstance(sources, list) else [],
        'model': row['model'],
        'provider': provider or '',
        'generatedAt': row['completed_at'],
        'updatedAt': row['updated_at'],
    }


def _repair_interrupted_items(run_id: int, rows) -> list:
    interrupted = []
    with _jobs_lock:
        for row in rows:
            if row['status'] in ITEM_ACTIVE_STATUSES and row['id'] not in _active_items:
                interrupted.append(row['id'])
    for item_id in interrupted:
        _update_item(
            item_id,
            status='failed',
            error='Answer generation was interrupted. Please retry this answer.',
        )
    if not interrupted:
        return rows
    with get_connection() as connection:
        return connection.execute(
            """
            SELECT * FROM answer_generation_items
            WHERE run_id = ? ORDER BY section, id
            """,
            (run_id,),
        ).fetchall()


def get_results(context: dict, user_id: int) -> dict | None:
    run = _get_run(context, user_id)
    if run is None:
        return None
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT * FROM answer_generation_items
            WHERE run_id = ? ORDER BY section, id
            """,
            (run['id'],),
        ).fetchall()
    rows = _repair_interrupted_items(run['id'], rows)
    branch_id, year, pattern, semester, subject = _context_key(context)
    return {
        'status': run['status'],
        'branchId': branch_id,
        'year': year,
        'pattern': pattern,
        'semester': semester,
        'subject': subject,
        'summary': {
            'selectedCount': run['selected_count'],
            'completedCount': run['completed_count'],
            'failedCount': run['failed_count'],
            'model': run['model'],
            'generatedAt': run['updated_at'] if run['status'] == 'completed' else None,
        },
        'answers': [_row_to_item(row) for row in rows],
    }


def _get_item_for_user(item_id: int, user_id: int):
    with get_connection() as connection:
        return connection.execute(
            """
            SELECT i.*, r.user_id, r.branch_id, r.academic_year, r.pattern,
                   r.semester, r.subject, r.status AS run_status
            FROM answer_generation_items i
            JOIN answer_generation_runs r ON r.id = i.run_id
            WHERE i.id = ? AND r.user_id = ?
            """,
            (item_id, user_id),
        ).fetchone()


def regenerate_item(item_id: int, user_id: int) -> dict:
    item = _get_item_for_user(item_id, user_id)
    if item is None:
        raise AnswerGenerationError('Answer item not found.')
    settings = get_settings()
    context = {
        'branchId': item['branch_id'],
        'year': item['academic_year'],
        'pattern': item['pattern'],
        'semester': item['semester'],
        'subject': item['subject'],
    }
    _rag_scope(context)
    if settings.answer_provider == "gemini":
        if not _has_provider_credentials(settings):
            _update_item(item_id, status='failed', error='No AI answer provider is configured in backend/.env.')
            return _row_to_item(_get_item_for_user(item_id, user_id))
    else:
        try:
            ensure_model_available(settings)
        except OllamaError as exc:
            _update_item(item_id, status='failed', error=str(exc))
            return _row_to_item(_get_item_for_user(item_id, user_id))

    with _jobs_lock:
        if item_id in _active_items:
            return _row_to_item(item)
        _active_items.add(item_id)
    _update_item(item_id, status='queued', error='')
    _executor.submit(_run_single_item_job, item_id, user_id)
    return _row_to_item(_get_item_for_user(item_id, user_id))


def _run_single_item_job(item_id: int, user_id: int) -> None:
    try:
        item = _get_item_for_user(item_id, user_id)
        if item is None:
            return
        settings = get_settings()
        with _jobs_lock:
            _active_items.add(item_id)
        try:
            _update_item(item_id, status='generating', error='')
            answer, sources, provider, model_name = _generate_answer(
                {
                    'id': item['question_key'],
                    'section': item['section'],
                    'text': item['question_text'],
                    'marks': item['marks'],
                },
                settings,
            )
            _update_item(
                item_id,
                status='completed',
                answer_json=json.dumps(answer, ensure_ascii=False),
                sources_json=json.dumps(sources, ensure_ascii=False),
                edited=0,
                error='',
                model=model_name,
                provider_used=provider,
                completed_at=_now(),
            )
        except (OllamaError, AnswerGenerationError) as exc:
            _update_item(item_id, status='failed', error=str(exc))
        except Exception as exc:
            _update_item(
                item_id,
                status='failed',
                error='Answer generation failed unexpectedly. Please retry.',
            )
            logger.exception('Unexpected answer regeneration failure %s: %s', item_id, exc)
        finally:
            with _jobs_lock:
                _active_items.discard(item_id)
            counts = _counts_for_run(item['run_id'])
            _update_run(
                item['run_id'],
                completed_count=counts['completed'],
                failed_count=counts['failed'],
            )
    except Exception:
        logger.exception('Could not start answer regeneration for item %s', item_id)


def update_answer(item_id: int, user_id: int, answer: dict) -> dict:
    item = _get_item_for_user(item_id, user_id)
    if item is None:
        raise AnswerGenerationError('Answer item not found.')
    sanitized = _sanitize_edited_answer(answer)
    _update_item(
        item_id,
        status='completed',
        answer_json=json.dumps(sanitized, ensure_ascii=False),
        edited=1,
        error='',
        completed_at=item['completed_at'] or _now(),
    )
    return _row_to_item(_get_item_for_user(item_id, user_id))


def _sanitize_edited_answer(answer: dict) -> dict:
    intro = _clean_text(answer.get('intro'))
    if not intro:
        raise AnswerGenerationError('The edited answer needs an introduction.')
    sections = []
    for raw_section in answer.get('sections') or []:
        if not isinstance(raw_section, dict):
            continue
        heading = _clean_text(raw_section.get('heading'))[:200]
        points = _clean_points(raw_section.get('points'))
        if heading and points:
            sections.append({'heading': heading, 'points': points[:20]})
    if not sections:
        raise AnswerGenerationError('The edited answer needs at least one section with points.')

    diagram = None
    raw_diagram = answer.get('diagram')
    if isinstance(raw_diagram, dict):
        code = str(raw_diagram.get('code') or '').strip()
        if code:
            diagram = {
                'type': 'mermaid',
                'title': _clean_text(raw_diagram.get('title'))[:200]
                or 'Generated diagram',
                'code': code[:6000],
            }
    return {
        'intro': intro[:5000],
        'sections': sections,
        'diagram': diagram,
        'insufficientContext': bool(answer.get('insufficientContext')),
    }


def get_asset_path(item_id: int, user_id: int, asset_index: int) -> Path:
    item = _get_item_for_user(item_id, user_id)
    if item is None:
        raise AnswerGenerationError('Answer item not found.')
    try:
        sources = json.loads(item['sources_json'] or '[]')
    except json.JSONDecodeError:
        sources = []
    assets = [
        asset
        for source in sources
        for asset in (source.get('imageAssets') or [])
        if asset.get('assetPath')
    ]
    if asset_index < 0 or asset_index >= len(assets):
        raise AnswerGenerationError('Reference image not found.')
    path = (ROOT_DIR / assets[asset_index]['assetPath']).resolve()
    try:
        path.relative_to(RAG_ASSETS_ROOT.resolve())
    except ValueError as exc:
        raise AnswerGenerationError('Reference image path is not allowed.') from exc
    if not path.is_file():
        raise AnswerGenerationError('Reference image file is missing.')
    return path
