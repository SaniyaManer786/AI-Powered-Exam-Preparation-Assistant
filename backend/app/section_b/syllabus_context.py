import re
from dataclasses import dataclass

from ..database import get_connection
from ..ingestion.metadata import match_subject_name, normalize_subject_name


class SyllabusContentError(RuntimeError):
    pass


@dataclass(frozen=True)
class SyllabusUnit:
    number: str
    title: str
    content: str


@dataclass(frozen=True)
class SyllabusContext:
    document_id: int
    file_name: str
    subject_name: str
    course_code: str
    units: list[SyllabusUnit]


UNIT_RE = re.compile(r'(?i)^\s*unit\s+([ivxlcdm\d]+)\b[\s:.\-]*(.*)$')
COURSE_CONTENTS_RE = re.compile(r'(?i)^\s*(course\s+)?contents?\s*:?\s*$')
STOP_RE = re.compile(
    r'(?i)^\s*(textbooks?|reference\s+books?|e[-\s]?books?|books?\b|'
    r'online\s+resources?|web\s+resources?|moocs?)\b'
)
NOISE_RE = re.compile(
    r'(?i)^\s*(mapping\s+of\s+course.*|outcomes?\s+for\s+unit.*|CO\s*\d+.*|'
    r'curriculum\s+for|savitribai\s+phule|BE\s*\(|final\s+year|'
    r'semester\s+[ivx]+|---\s*page\s+\d+\s*---|\d{1,3})\s*$'
)
HEADER_RE = re.compile(
    r'(?i)curriculum\s+for\s+final\s+year|savitribai\s+phule\s+pune\s+university|'
    r'BE\s*\(information\s+technology\)\s+syllabus|---\s*page\s+\d+\s*---'
)
HOURS_RE = re.compile(r'^\(?\s*\d{1,2}\s*(?:hrs?|hours?)\s*\)?$', re.IGNORECASE)

ROMAN_VALUES = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100, 'D': 500, 'M': 1000}
INT_TO_ROMAN = {
    1: 'I', 2: 'II', 3: 'III', 4: 'IV', 5: 'V', 6: 'VI', 7: 'VII', 8: 'VIII'
}


def _roman_value(value: str) -> int:
    total = 0
    previous = 0
    for character in reversed(value.upper()):
        current = ROMAN_VALUES.get(character, 0)
        total += -current if current < previous else current
        previous = max(previous, current)
    return total


def canonical_unit(value: object) -> str:
    text = str(value or '').strip().upper()
    text = re.sub(r'^\s*UNIT\s*', '', text).strip(' :.-')
    if text.isdigit():
        return INT_TO_ROMAN.get(int(text), text)
    if all(character in ROMAN_VALUES for character in text):
        number = _roman_value(text)
        return INT_TO_ROMAN.get(number, text)
    return text


def _clean_line(value: str) -> str:
    return re.sub(r'\s+', ' ', value.replace('\u2013', '-').replace('\u2014', '-')).strip()


def _subject_start(lines: list[str], subject_name: str, course_code: str) -> int | None:
    subject_key = normalize_subject_name(subject_name)
    code_key = re.sub(r'[^A-Za-z0-9]', '', course_code or '').upper()
    for index, line in enumerate(lines):
        if not COURSE_CONTENTS_RE.match(line):
            continue
        window = ' '.join(lines[max(0, index - 80):index])
        normalised_window = normalize_subject_name(window)
        compact_window = re.sub(r'[^A-Za-z0-9]', '', window).upper()
        if subject_key in normalised_window or (code_key and code_key in compact_window):
            return index
    return None


def _next_course_contents(lines: list[str], start: int) -> int:
    for index in range(start + 1, len(lines)):
        if COURSE_CONTENTS_RE.match(lines[index]):
            return index
    return len(lines)


def _next_title(lines: list[str], start: int) -> tuple[str, int]:
    index = start
    while index < len(lines):
        candidate = lines[index]
        if UNIT_RE.match(candidate) or STOP_RE.match(candidate):
            break
        if candidate and not HOURS_RE.match(candidate) and not NOISE_RE.match(candidate):
            return candidate, index
        index += 1
    return '', start


def extract_units(
    content: str, subject_name: str = '', course_code: str = ''
) -> list[SyllabusUnit]:
    lines = [_clean_line(line) for line in content.splitlines()]
    lines = [line for line in lines if line]
    start = _subject_start(lines, subject_name, course_code) if subject_name else None
    if start is None:
        for candidate in range(len(lines)):
            if not COURSE_CONTENTS_RE.match(lines[candidate]):
                continue
            for lookahead in range(candidate + 1, min(len(lines), candidate + 4)):
                if UNIT_RE.match(lines[lookahead]):
                    start = candidate
                    break
            if start is not None:
                break
    if start is None:
        for index, line in enumerate(lines):
            if UNIT_RE.match(line):
                start = max(0, index - 1)
                break
    if start is None:
        return []

    units: list[SyllabusUnit] = []
    current_number = ''
    current_title = ''
    body: list[str] = []

    def flush() -> None:
        if not current_number:
            return
        content_text = ' '.join(body).strip()
        content_text = re.sub(r'\s+', ' ', content_text)[:1800].strip()
        units.append(
            SyllabusUnit(
                number=current_number,
                title=current_title or f'Unit {current_number}',
                content=content_text,
            )
        )

    index = start
    end = _next_course_contents(lines, start)
    while index < end:
        line = lines[index]
        if STOP_RE.match(line):
            break
        unit_match = UNIT_RE.match(line)
        if unit_match:
            flush()
            current_number = canonical_unit(unit_match.group(1))
            current_title = _clean_line(unit_match.group(2)).strip(' :.-')
            body = []
            if not current_title:
                next_title, next_index = _next_title(lines, index + 1)
                current_title = next_title.strip(' :.-')
                index = next_index
            index += 1
            continue
        if current_number:
            if (
                not NOISE_RE.match(line)
                and not HEADER_RE.search(line)
                and not HOURS_RE.match(line)
                and not re.match(r'(?i)^CO\d+\b', line)
            ):
                body.append(line)
        index += 1
    flush()
    return units


def load_syllabus_context(context: dict) -> SyllabusContext | None:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT d.id AS document_id, d.file_name, s.subject_name, s.course_code,
                   t.content
            FROM syllabus_documents d
            JOIN syllabus_subjects s ON s.syllabus_document_id = d.id
            LEFT JOIN syllabus_document_text t ON t.syllabus_document_id = d.id
            WHERE d.extraction_status != 'failed'
              AND s.branch_id = ? AND s.academic_year = ? AND s.pattern = ?
              AND s.semester = ?
            """,
            (
                context['branchId'],
                context['year'],
                context['pattern'],
                context['semester'],
            ),
        ).fetchall()
    if not rows:
        return None

    names = []
    seen = set()
    for row in rows:
        if row['subject_name'] not in seen:
            names.append(row['subject_name'])
            seen.add(row['subject_name'])
    resolved = match_subject_name(context['subject'], names)
    if not resolved:
        return None

    selected = next((row for row in rows if row['subject_name'] == resolved), None)
    if selected is None or not (selected['content'] or '').strip():
        return None

    units = extract_units(
        selected['content'], selected['subject_name'], selected['course_code']
    )
    if not units:
        raise SyllabusContentError(
            'Unit-wise syllabus content could not be read for the selected subject.'
        )
    return SyllabusContext(
        document_id=selected['document_id'],
        file_name=selected['file_name'],
        subject_name=selected['subject_name'],
        course_code=selected['course_code'],
        units=units,
    )
