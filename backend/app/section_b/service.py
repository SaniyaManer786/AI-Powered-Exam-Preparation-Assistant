import json
import logging
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from ..answer_generation.provider_client import (
    ProviderError,
    generate_json_with_fallback,
)
from ..config import get_settings
from ..database import get_connection
from ..pyq_analysis.service import get_analysis_result
from ..pyq_analysis.similarity import normalize_question_text, similarity_score
from .ollama_client import OllamaError, ensure_model_available, generate_json
from .syllabus_context import (
    SyllabusContentError,
    SyllabusContext,
    canonical_unit,
    load_syllabus_context,
)

logger = logging.getLogger(__name__)

_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='section-b')
_active_jobs: set[tuple] = set()
_jobs_lock = threading.Lock()


class SectionBError(RuntimeError):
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


def _job_key(context: dict, user_id: int) -> tuple:
    return (user_id, *_context_key(context))


def _section_b_model_name(settings) -> str:
    if settings.section_b_provider == 'gemini':
        return settings.gemini_model
    return settings.ollama_model


def _has_cloud_credentials(settings) -> bool:
    return bool(
        settings.gemini_api_key
        or settings.groq_api_key
        or (settings.cloudflare_api_token and settings.cloudflare_account_id)
    )


def _generate_unit_questions(prompt: str, settings) -> tuple[str, str]:
    if settings.section_b_provider == 'ollama':
        text = generate_json(prompt, settings)
        return text, settings.ollama_model

    try:
        response = generate_json_with_fallback(
            prompt,
            settings,
            max_tokens=settings.gemini_max_output_tokens,
            temperature=settings.gemini_temperature,
        )
    except ProviderError as exc:
        detail = (exc.detail or '').strip()
        message = 'Section B AI provider failed to generate questions.'
        if detail:
            message = f'{message} {detail[:220]}'
        raise SectionBError(message) from exc
    return response.text, response.model or settings.gemini_model


def _get_run(context: dict, user_id: int):
    branch_id, year, pattern, semester, subject = _context_key(context)
    with get_connection() as connection:
        return connection.execute(
            """
            SELECT * FROM section_b_runs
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
        'syllabus_document_id',
        'unit_count',
        'question_count',
        'error',
    }
    fields = {key: value for key, value in values.items() if key in allowed}
    if not fields:
        return
    assignments = ', '.join(f'{key} = ?' for key in fields)
    with get_connection() as connection:
        connection.execute(
            f'UPDATE section_b_runs SET {assignments}, updated_at = ? WHERE id = ?',
            (*fields.values(), _now(), run_id),
        )


def _reset_run(
    context: dict,
    user_id: int,
    *,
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
            SELECT id FROM section_b_runs
            WHERE user_id = ? AND branch_id = ? AND academic_year = ?
              AND pattern = ? AND semester = ? AND subject = ?
            """,
            (user_id, branch_id, year, pattern, semester, subject),
        ).fetchone()
        if run:
            run_id = run['id']
            connection.execute(
                'DELETE FROM section_b_questions WHERE run_id = ?', (run_id,)
            )
            connection.execute(
                """
                UPDATE section_b_runs SET status = ?, stage = ?, model = ?,
                    syllabus_document_id = NULL, unit_count = 0,
                    question_count = 0, error = ?, updated_at = ?
                WHERE id = ?
                """,
                (status, stage, model, error, now, run_id),
            )
            return run_id

        cursor = connection.execute(
            """
            INSERT INTO section_b_runs (
                user_id, branch_id, academic_year, pattern, semester, subject,
                status, stage, model, unit_count, question_count, error,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?, ?)
            """,
            (
                user_id, branch_id, year, pattern, semester, subject,
                status, stage, model, error, now, now,
            ),
        )
        return cursor.lastrowid


def _status_from_run(run) -> dict:
    return {
        'status': run['status'],
        'stage': run['stage'],
        'model': run['model'] or _section_b_model_name(get_settings()),
        'unitCount': run['unit_count'],
        'questionCount': run['question_count'],
        'error': run['error'],
        'generatedAt': run['updated_at'] if run['status'] == 'completed' else None,
    }


def get_status(context: dict, user_id: int) -> dict:
    run = _get_run(context, user_id)
    if run is None:
        return {
            'status': 'not_started',
            'stage': '',
            'model': _section_b_model_name(get_settings()),
            'unitCount': 0,
            'questionCount': 0,
            'error': '',
            'generatedAt': None,
        }
    if run['status'] in ('queued', 'generating', 'validating'):
        with _jobs_lock:
            active = _job_key(context, user_id) in _active_jobs
        if not active:
            _update_run(
                run['id'],
                status='failed',
                stage='',
                error='Section B generation was interrupted. Please retry.',
            )
            run = _get_run(context, user_id)
    return _status_from_run(run)


def start_generation(context: dict, user_id: int, force: bool = False) -> dict:
    settings = get_settings()
    key = _job_key(context, user_id)

    with _jobs_lock:
        if key in _active_jobs:
            return get_status(context, user_id)

    run = _get_run(context, user_id)
    if run and run['status'] == 'completed' and not force:
        return _status_from_run(run)

    model_name = _section_b_model_name(settings)
    if settings.section_b_provider == 'gemini':
        if not _has_cloud_credentials(settings):
            _reset_run(
                context,
                user_id,
                status='failed',
                stage='',
                model=model_name,
                error='No cloud AI provider is configured for Section B generation.',
            )
            failed_run = _get_run(context, user_id)
            return _status_from_run(failed_run)
        waiting_stage = 'Waiting for Gemini Flash to generate Section B questions...'
    else:
        try:
            ensure_model_available(settings)
        except OllamaError as exc:
            _reset_run(
                context,
                user_id,
                status='failed',
                stage='',
                model=settings.ollama_model,
                error=str(exc),
            )
            failed_run = _get_run(context, user_id)
            return _status_from_run(failed_run)
        waiting_stage = 'Waiting for the local Qwen model...'

    with _jobs_lock:
        if key in _active_jobs:
            return get_status(context, user_id)
        _active_jobs.add(key)

    try:
        run_id = _reset_run(
            context,
            user_id,
            status='queued',
            stage=waiting_stage,
            model=model_name,
        )
    except Exception:
        with _jobs_lock:
            _active_jobs.discard(key)
        raise

    _executor.submit(_run_generation_job, run_id, dict(context), user_id)
    run = _get_run(context, user_id)
    return _status_from_run(run)


def _run_generation_job(run_id: int, context: dict, user_id: int) -> None:
    settings = get_settings()
    key = _job_key(context, user_id)
    model_name = _section_b_model_name(settings)
    try:
        _update_run(
            run_id,
            status='generating',
            stage='Reading the selected subject syllabus...',
        )
        syllabus = load_syllabus_context(context)
        if syllabus is None:
            raise SectionBError(
                'Syllabus content is not available for the selected subject, '
                'so Section B questions cannot be generated.'
            )

        _update_run(
            run_id,
            syllabus_document_id=syllabus.document_id,
            unit_count=len(syllabus.units),
            stage='Comparing syllabus units with Section A PYQ coverage...',
        )
        analysis = get_analysis_result(context, user_id)
        section_a_groups = analysis['groups'] if analysis else []

        generated_items: list[dict] = []
        total_units = len(syllabus.units)
        for position, unit in enumerate(syllabus.units, start=1):
            _update_run(
                run_id,
                stage=(
                    f'Generating Unit {unit.number} questions '
                    f'({position}/{total_units}) with {model_name}...'
                ),
            )
            raw_response, used_model = _generate_unit_questions(
                _build_unit_prompt(syllabus, unit, section_a_groups, settings),
                settings,
            )
            if used_model:
                model_name = used_model
                _update_run(run_id, model=model_name)
            for item in _parse_generated_questions(raw_response):
                item['unitNumber'] = unit.number
                generated_items.append(item)

        _update_run(
            run_id,
            status='validating',
            stage='Checking units, duplicates, and priority...',
        )
        questions = _prepare_question_items(
            generated_items, syllabus, section_a_groups, settings
        )
        if not questions:
            raise SectionBError(
                'The AI provider did not return usable syllabus-based questions. '
                'Please retry.'
            )

        _persist_questions(run_id, questions, model_name)
        _update_run(
            run_id,
            status='completed',
            stage='Completed',
            model=model_name,
            unit_count=len(syllabus.units),
            question_count=len(questions),
            error='',
        )
        logger.info(
            'Section B generation completed for %s with %s questions',
            context['subject'],
            len(questions),
        )
    except (OllamaError, SyllabusContentError, SectionBError) as exc:
        _delete_questions(run_id)
        _update_run(run_id, status='failed', stage='', error=str(exc))
        logger.warning('Section B generation failed for %s: %s', context['subject'], exc)
    except Exception as exc:
        _delete_questions(run_id)
        _update_run(
            run_id,
            status='failed',
            stage='',
            error='Section B generation failed unexpectedly. Please retry.',
        )
        logger.exception('Unexpected Section B generation failure: %s', exc)
    finally:
        with _jobs_lock:
            _active_jobs.discard(key)


def _build_unit_prompt(
    syllabus: SyllabusContext, unit, groups: list[dict], settings
) -> str:
    marks = sorted(
        {
            int(group['marks'])
            for group in groups
            if isinstance(group.get('marks'), int) and 0 < group['marks'] <= 20
        }
    )
    if not marks:
        marks = [4, 6, 8, 10]

    covered = []
    for group in sorted(groups, key=lambda item: item.get('frequency', 0), reverse=True)[:30]:
        text = re.sub(r'\s+', ' ', group.get('representativeQuestion', '')).strip()
        if text:
            covered.append(f'- {text[:180]}')
    if not covered:
        covered.append('- No Section A PYQ questions are available for this subject.')

    questions_per_unit = settings.section_b_questions_per_unit
    return f"""You create university exam practice questions for SPPU engineering students.

STRICT RULES:
1. Use only the syllabus topics explicitly listed in the UNIT section below.
2. Do not invent, add, or import topics that are not present in the unit content.
3. Do not copy, closely paraphrase, or reuse the Section A PYQ questions listed below.
4. Each question must be self-contained, exam-oriented, and answerable from the syllabus.
5. The topicName must use a phrase that appears in the unit title or content.
6. Marks must be one of these allowed values: {', '.join(str(mark) for mark in marks)}.
7. Generate exactly {questions_per_unit} different questions for this unit.
8. Return JSON only. Do not return markdown, explanations, or answer text.

Required JSON shape:
{{
  "questions": [
    {{
      "unitNumber": "{unit.number}",
      "topicName": "topic from the unit",
      "question": "exam question text",
      "marks": {marks[0]}
    }}
  ]
}}

Subject: {syllabus.subject_name}
Course code: {syllabus.course_code}

UNIT {unit.number}: {unit.title}
Content: {unit.content[:1400]}

SECTION A PYQ QUESTIONS TO AVOID:
{chr(10).join(covered)}
"""


def _parse_generated_questions(raw_response: str) -> list[dict]:
    text = raw_response.strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start = text.find('{')
        end = text.rfind('}')
        if start == -1 or end <= start:
            raise SectionBError('The AI provider did not return valid JSON questions.')
        try:
            data = json.loads(text[start:end + 1])
        except json.JSONDecodeError as exc:
            raise SectionBError('The AI provider did not return valid JSON questions.') from exc

    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        for key in ('questions', 'data', 'items', 'results'):
            items = data.get(key)
            if isinstance(items, list):
                return [item for item in items if isinstance(item, dict)]
    raise SectionBError('The AI provider response did not contain a questions list.')


def _clean_question_text(value: object) -> str:
    text = re.sub(r'\s+', ' ', str(value or '')).strip()
    text = re.sub(r'[*_`#]+', '', text)
    text = re.sub(r'(?i)^Q(?:uestion)?\s*[\d.)\s:-]+', '', text).strip()
    text = re.sub(r'\s*\[\s*\d{1,2}\s*(?:marks?)?\s*\]\s*$', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\s*\(\s*\d{1,2}\s*(?:marks?)?\s*\)\s*$', '', text, flags=re.IGNORECASE)
    return text[:600].strip()


def _topic_supported(topic: str, unit) -> bool:
    topic_tokens = set(normalize_question_text(topic).split())
    if not topic_tokens:
        return False
    unit_tokens = set(
        normalize_question_text(f'{unit.title} {unit.content}').split()
    )
    return len(topic_tokens & unit_tokens) / len(topic_tokens) >= 0.35


def _choose_marks(value: object, groups: list[dict]) -> int:
    try:
        marks = int(value)
    except (TypeError, ValueError):
        marks = 8
    allowed = sorted(
        {
            int(group['marks'])
            for group in groups
            if isinstance(group.get('marks'), int) and 0 < group['marks'] <= 20
        }
    )
    if not allowed:
        allowed = [4, 6, 8, 10]
    if marks in allowed:
        return marks
    return min(allowed, key=lambda item: abs(item - marks))


def _unit_coverage(unit, groups: list[dict]) -> str:
    if not groups:
        return 'low'
    title = normalize_question_text(unit.title)
    if not title:
        return 'low'
    scores = [
        similarity_score(title, group.get('normalizedQuestion', ''))
        for group in groups
        if group.get('normalizedQuestion')
    ]
    hits = sum(1 for score in scores if score >= 0.2)
    if hits >= 3:
        return 'high'
    if hits:
        return 'medium'
    return 'low'


def _priority_for(
    normalized_text: str,
    unit,
    groups: list[dict],
    coverage: str,
) -> str:
    if not groups:
        return 'High'
    max_similarity = max(
        (
            similarity_score(normalized_text, group.get('normalizedQuestion', ''))
            for group in groups
            if group.get('normalizedQuestion')
        ),
        default=0.0,
    )
    if coverage == 'high' and max_similarity >= 0.5:
        return 'Low'
    if max_similarity >= 0.5:
        return 'Medium'
    if coverage == 'low' or max_similarity < 0.22:
        return 'High'
    return 'Medium'


def _prepare_questions(
    raw_response: str,
    syllabus: SyllabusContext,
    groups: list[dict],
    settings,
) -> list[dict]:
    return _prepare_question_items(
        _parse_generated_questions(raw_response), syllabus, groups, settings
    )


def _prepare_question_items(
    generated_items: list[dict],
    syllabus: SyllabusContext,
    groups: list[dict],
    settings,
) -> list[dict]:
    units = {unit.number: unit for unit in syllabus.units}
    section_a_normalized = [
        group['normalizedQuestion']
        for group in groups
        if group.get('normalizedQuestion')
    ]
    duplicate_threshold = settings.section_b_duplicate_threshold
    group_threshold = settings.section_b_group_threshold
    coverage = {unit.number: _unit_coverage(unit, groups) for unit in syllabus.units}

    accepted: list[dict] = []
    group_number = 0
    for item in generated_items:
        unit = units.get(canonical_unit(item.get('unitNumber')))
        if unit is None:
            continue
        text = _clean_question_text(item.get('question') or item.get('text'))
        normalized = normalize_question_text(text)
        if len(text) < 15 or not normalized:
            continue
        if any(
            similarity_score(normalized, pyq_text) >= duplicate_threshold
            for pyq_text in section_a_normalized
        ):
            continue

        best_group = None
        best_similarity = 0.0
        duplicate = False
        for existing in accepted:
            score = similarity_score(normalized, existing['normalizedText'])
            if score >= duplicate_threshold:
                duplicate = True
                break
            if score > best_similarity:
                best_similarity = score
                best_group = existing
        if duplicate:
            continue

        topic = _clean_question_text(item.get('topicName'))
        if not _topic_supported(topic, unit):
            topic = unit.title

        if best_group and best_similarity >= group_threshold:
            group_key = best_group['groupKey']
        else:
            group_number += 1
            group_key = f'B{group_number}'

        from ..question_quality import resolve_marks, validate_question_text
        validation = validate_question_text(text)
        if not validation.is_valid:
            continue
        resolved = resolve_marks(_choose_marks(item.get('marks'), groups))
        accepted.append(
            {
                'unitNumber': unit.number,
                'topicName': topic,
                'text': text,
                'normalizedText': normalized,
                'marks': resolved.effective_marks,
                'originalMarks': resolved.original_marks,
                'effectiveMarks': resolved.effective_marks,
                'marksSource': resolved.marks_source,
                'isValid': 1,
                'invalidReason': '',
                'priority': _priority_for(
                    normalized, unit, groups, coverage[unit.number]
                ),
                'groupKey': group_key,
            }
        )
    return accepted


def _delete_questions(run_id: int) -> None:
    with get_connection() as connection:
        connection.execute(
            'DELETE FROM section_b_questions WHERE run_id = ?', (run_id,)
        )


def _persist_questions(run_id: int, questions: list[dict], model: str) -> None:
    now = _now()
    with get_connection() as connection:
        connection.execute(
            'DELETE FROM section_b_questions WHERE run_id = ?', (run_id,)
        )
        for question in questions:
            connection.execute(
                """
                INSERT INTO section_b_questions (
                    run_id, unit_number, topic_name, question_text,
                    normalized_text, marks, original_marks, effective_marks, marks_source, is_valid, invalid_reason,
                    priority, source, model, group_key, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    question['unitNumber'],
                    question['topicName'],
                    question['text'],
                    question['normalizedText'],
                    question.get('effectiveMarks', question.get('marks', 0)),
                    question.get('originalMarks'),
                    question.get('effectiveMarks', question.get('marks', 0)),
                    question.get('marksSource', 'default'),
                    int(question.get('isValid', 1)),
                    question.get('invalidReason', ''),
                    question['priority'],
                    'Syllabus Based / Non-PYQ',
                    model,
                    question['groupKey'],
                    now,
                ),
            )


def get_results(context: dict, user_id: int) -> dict | None:
    run = _get_run(context, user_id)
    if run is None or run['status'] != 'completed':
        return None
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT * FROM section_b_questions
            WHERE run_id = ?
            ORDER BY CASE priority
                WHEN 'High' THEN 0 WHEN 'Medium' THEN 1 WHEN 'Low' THEN 2 ELSE 3
            END, unit_number, id
            """,
            (run['id'],),
        ).fetchall()
    branch_id, year, pattern, semester, subject = _context_key(context)
    return {
        'status': run['status'],
        'branchId': branch_id,
        'year': year,
        'pattern': pattern,
        'semester': semester,
        'subject': subject,
        'summary': {
            'unitCount': run['unit_count'],
            'questionCount': run['question_count'],
            'model': run['model'],
            'generatedAt': run['updated_at'],
        },
        'questions': [
            {
                'id': row['id'],
                'unitNumber': row['unit_number'],
                'topicName': row['topic_name'],
                'text': row['question_text'],
                'marks': row['marks'],
                'priority': row['priority'],
                'source': row['source'],
                'model': row['model'],
                'groupKey': row['group_key'],
            }
            for row in rows
        ],
    }
