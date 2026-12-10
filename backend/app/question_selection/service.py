from datetime import datetime, timezone

from ..answer_generation.service import _question_maps
from ..database import get_connection


class SelectionError(RuntimeError):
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


def _normalize_ids(question_ids: list[str]) -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw_id in question_ids:
        question_id = str(raw_id or '').strip().upper()
        if not question_id or question_id in seen:
            continue
        seen.add(question_id)
        cleaned.append(question_id)
    return cleaned


def _to_payload(context: dict, question_ids: list[str], questions: list[dict]) -> dict:
    branch_id, year, pattern, semester, subject = _context_key(context)
    return {
        'branchId': branch_id,
        'year': year,
        'pattern': pattern,
        'semester': semester,
        'subject': subject,
        'questionIds': question_ids,
        'questions': questions,
    }


def get_selection(context: dict, user_id: int) -> dict:
    branch_id, year, pattern, semester, subject = _context_key(context)
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT * FROM question_selections
            WHERE user_id = ? AND branch_id = ? AND academic_year = ?
              AND pattern = ? AND semester = ? AND subject = ?
            ORDER BY rowid
            """,
            (user_id, branch_id, year, pattern, semester, subject),
        ).fetchall()
    questions = [
        {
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
        for row in rows
    ]
    return _to_payload(context, [question['id'] for question in questions], questions)


def save_selection(context: dict, user_id: int, question_ids: list[str]) -> dict:
    normalized = _normalize_ids(question_ids)
    section_a, section_b = _question_maps(context, user_id)
    available = {**section_a, **section_b}
    resolved = [available[question_id] for question_id in normalized if question_id in available]

    if normalized and not resolved:
        raise SelectionError(
            'None of the selected questions are available for this subject. '
            'Reload the questions and try again.'
        )

    branch_id, year, pattern, semester, subject = _context_key(context)
    now = _now()
    with get_connection() as connection:
        connection.execute(
            """
            DELETE FROM question_selections
            WHERE user_id = ? AND branch_id = ? AND academic_year = ?
              AND pattern = ? AND semester = ? AND subject = ?
            """,
            (user_id, branch_id, year, pattern, semester, subject),
        )
        for question in resolved:
            connection.execute(
                """
                INSERT INTO question_selections (
                    user_id, branch_id, academic_year, pattern, semester, subject,
                    question_key, section, source_question_id, question_text,
                    marks, original_marks, effective_marks, marks_source,
                    priority, unit_number, topic_name, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    branch_id,
                    year,
                    pattern,
                    semester,
                    subject,
                    question['id'],
                    question['section'],
                    question['sourceQuestionId'],
                    question['text'],
                    question.get('effectiveMarks', question.get('marks', 0)),
                    question.get('originalMarks'),
                    question.get('effectiveMarks', question.get('marks', 0)),
                    question.get('marksSource', ''),
                    question.get('priority', ''),
                    question.get('unitNumber', ''),
                    question.get('topicName', ''),
                    now,
                    now,
                ),
            )
    return get_selection(context, user_id)
