import re
from dataclasses import dataclass

from .extractor import PageContent
from .metadata import (
    SEM_SHORT_RE,
    SEMESTER_RE,
    ROMAN_SEMESTERS,
    YEAR_SEMESTERS,
    first_semester_for_year,
    normalize_semester,
    normalize_subject_name,
)

CODE_RE = re.compile(r'^(\d{6}[A-Z]?(?:\([A-Z]\))?)\s*[:.\-–]?\s*(.*)$')
CODE_ONLY_RE = re.compile(r'^(\d{6}[A-Z]?(?:\([A-Z]\))?)$')
NUMERIC_RE = re.compile(r'^\s*[-–\d.]+\s*$')
NAME_HOURS_RE = re.compile(r'^([A-Za-z][A-Za-z0-9 &(),.\'’/+\-–:]*?)\s+(\d{1,2})$')
NOISE_RE = re.compile(
    r'(?i)\b(course\s*(code|name)?|teaching\s*scheme|examination\s*scheme|'
    r'in-?sem|end-?sem|'
    r'abbreviations?|guidelines?|sr\.?\s*no\.?|page\s*(no|number)?|'
    r'semester|unit\s+|reference|text\s*book|course\s*outcome|'
    r'program\s*(outcomes?|specific\s*outcomes?)|table\s*[-–]|prologue|index|'
    r'savitribai|phule|university|faculty|board\s*of\s*studies|'
    r'prerequisites?|edition|isbn|publisher|co-?po|mapping|options?|'
    r'acknowledg(e)?ment|task\s*force|curriculum\s*design|e-?books?)\b'
)
NON_THEORY_RE = re.compile(
    r'(?i)(\blab(oratory)?\b|\blaborator|\bworkshop\b|\bpractical\b|\btutorial\b|'
    r'\baudit\b|\binternship\b|\bseminar\b|\bmoocs?\b|'
    r'\bproject\s*(stage|based|work|phase|lab)\b|'
    r'\bopen\s*elective\b|^\s*elective\s*[- ]?\s*(i{1,3}|iv|v|vi)?\s*$|'
    r'\blab\s*practice\b|^\s*to\s+|\bexperiments?\b|'
    r'^\s*(study|measure|plot|verify|demonstrate|write|perform|conduct|'
    r'identify|explain|describe|construct|simulate)\b|^\([^)]*\)\s*$|'
    r'\bterm\s*work\b|\.pdf\b|^sem/p\b|^total\s+credits?\b|^to\s+study\b)'
)
UNIT_RE = re.compile(r'(?i)^\s*unit\s+[ivxlcdm\d]+\b')
URL_RE = re.compile(r'(?i)https?://|www\.')


@dataclass(frozen=True)
class ParsedSubject:
    semester: str
    name: str
    course_code: str
    source: str


def _clean(value: str) -> str:
    text = re.sub(r'\s+', ' ', value.replace('\n', ' ')).strip()
    text = re.sub(r'\s+[–-]\s*$', '', text)
    text = re.sub(r'\s+\d{1,2}$', '', text).strip()
    text = text.strip(' -–:;,*@&ηΩ')
    return re.sub(r'\s+', ' ', text).strip()


def _strip_column_numbers(value: str) -> str:
    return re.sub(r'(?:\s+\d{1,3}(?:\.\d+)?){2,}$', '', value).strip()


def _semester_from_token(token: str, academic_year: str, fallback: str) -> str:
    semester = normalize_semester(token)
    expected = YEAR_SEMESTERS.get(academic_year)
    if not semester:
        return fallback
    if not expected:
        return semester
    if semester in expected:
        return semester
    number = int(''.join(ch for ch in semester if ch.isdigit()) or 0)
    if number:
        return expected[0] if number % 2 == 1 else expected[1]
    return fallback


def _semester_from_text(value: str, fallback: str, academic_year: str) -> str:
    for line in value.splitlines()[:60]:
        stripped = line.strip()
        if len(stripped) > 100:
            continue
        match = SEMESTER_RE.search(stripped) or SEM_SHORT_RE.match(stripped)
        if match:
            semester = _semester_from_token(match.group(1), academic_year, fallback)
            if semester != fallback:
                return semester
    return fallback


def _is_theory_row(row: list[str], theory_index: int | None) -> bool:
    if theory_index is not None and theory_index < len(row):
        value = _clean(row[theory_index])
        if NUMERIC_RE.match(value):
            try:
                return float(value.replace('–', '-')) > 0
            except ValueError:
                return False
        return False
    numeric = sum(1 for cell in row if NUMERIC_RE.match(_clean(cell)))
    return numeric >= 2


def _is_valid_name(value: str) -> bool:
    text = _clean(value)
    if not 4 <= len(text) <= 130:
        return False
    if sum(character.isalpha() for character in text) < 3:
        return False
    if NOISE_RE.search(text) or NON_THEORY_RE.search(text):
        return False
    if UNIT_RE.search(text) or URL_RE.search(text):
        return False
    if len(text.split()) > 12:
        return False
    if re.search(r'(?i)\b(and|or|of|for|in|with|the|to)$', text):
        return False
    if re.fullmatch(r'[A-Za-z]?[A-Za-z/&() -]{0,8}\d{3,}[A-Za-z()/ -]*', text):
        return False
    return True


def _row_name_candidates(row: list[str]) -> list[tuple[int, str]]:
    candidates: list[tuple[int, str]] = []
    for index, cell in enumerate(row):
        value = _clean(cell)
        if not value or CODE_RE.match(value) or NUMERIC_RE.match(value):
            continue
        if re.search(r'[A-Za-z]', value):
            candidates.append((index, value))
    return candidates


def _find_theory_index(rows: list[list[str]]) -> int | None:
    for row in rows[:12]:
        for index, cell in enumerate(row):
            if 'theory' in _clean(cell).lower():
                return index
    return None


def _is_course_structure_table(rows: list[list[str]]) -> bool:
    if len(rows) < 2:
        return False
    has_course_header = False
    has_code = False
    for row in rows[:20]:
        joined = ' '.join(_clean(cell).lower() for cell in row)
        if 'course name' in joined or ('course' in joined and 'teaching scheme' in joined):
            has_course_header = True
        if any(CODE_RE.match(_clean(cell)) for cell in row):
            has_code = True
    if has_course_header or has_code:
        return True
    theory_index = _find_theory_index(rows)
    if theory_index is None:
        return False
    return sum(1 for row in rows if _is_theory_row(row, theory_index)) >= 2


def _parse_table_subjects(
    rows: list[list[str]], semester: str, theory_index: int | None, academic_year: str
) -> list[ParsedSubject]:
    subjects: list[ParsedSubject] = []
    index = 0
    while index < len(rows):
        row = rows[index]
        joined = ' '.join(_clean(cell).lower() for cell in row)
        semester_match = SEMESTER_RE.search(joined) or SEM_SHORT_RE.match(joined)
        if semester_match:
            semester = _semester_from_token(
                semester_match.group(1), academic_year, semester
            )
            index += 1
            continue

        code = ''
        name = ''
        for cell in row:
            match = CODE_RE.match(_clean(cell))
            if match:
                code = match.group(1)
                name = match.group(2)
                break

        if code:
            name_candidates = [
                value for _, value in _row_name_candidates(row)
                if value != code and not CODE_ONLY_RE.match(value)
            ]
            if not name and name_candidates and _is_valid_name(name_candidates[0]):
                name = name_candidates[0]
            lookahead = index + 1
            theory_ok = (
                _is_theory_row(row, theory_index) if theory_index is not None else False
            )
            while lookahead < len(rows) and lookahead <= index + 4:
                next_row = rows[lookahead]
                if any(CODE_RE.match(_clean(cell)) for cell in next_row):
                    break
                next_names = [
                    value
                    for _, value in _row_name_candidates(next_row)
                    if _is_valid_name(value)
                ]
                next_theory = (
                    _is_theory_row(next_row, theory_index)
                    if theory_index is not None
                    else True
                )
                if next_names and next_theory and theory_ok:
                    break
                if next_names:
                    if not name:
                        name = next_names[0]
                    elif not next_theory and len(name.split()) <= 5:
                        candidate = f'{name} {next_names[0]}'
                        if _is_valid_name(candidate):
                            name = candidate
                if next_theory:
                    theory_ok = True
                if len(name.split()) > 5:
                    break
                lookahead += 1
            if theory_index is not None and not theory_ok:
                index = max(index + 1, lookahead)
                continue
            name = _clean(name)
            if _is_valid_name(name):
                subjects.append(
                    ParsedSubject(
                        semester=semester,
                        name=name,
                        course_code=code,
                        source='table',
                    )
                )
            index = max(index + 1, lookahead)
            continue

        name_candidates = _row_name_candidates(row)
        if name_candidates:
            name = name_candidates[0][1]
            is_theory = _is_theory_row(row, theory_index)
            if not is_theory:
                name = ''
            else:
                lookahead = index + 1
                while lookahead < len(rows) and lookahead <= index + 2:
                    next_row = rows[lookahead]
                    if any(CODE_RE.match(_clean(cell)) for cell in next_row):
                        break
                    next_names = [value for _, value in _row_name_candidates(next_row)]
                    if next_names and not _is_theory_row(next_row, theory_index):
                        candidate = f'{name} {next_names[0]}'
                        if _is_valid_name(candidate):
                            name = candidate
                            index = lookahead
                        break
                    break
                name = _clean(name)
                if _is_valid_name(name):
                    subjects.append(
                        ParsedSubject(
                            semester=semester,
                            name=name,
                            course_code='',
                            source='table',
                        )
                    )
        index += 1
    return subjects


def _canonical_code(value: str) -> str:
    return re.sub(r'[^A-Za-z0-9]', '', value).upper()


def _is_blocked_code(code: str, blocked: set[str]) -> bool:
    if code in blocked:
        return True
    return any(
        len(code) == len(base) + 1 and code.startswith(base) and code[-1].isalpha()
        for base in blocked
    )


def _parse_code_text_subjects(
    pages: list[PageContent], fallback: str, academic_year: str
) -> list[ParsedSubject]:
    subjects: list[ParsedSubject] = []
    seen_codes: set[str] = set()
    blocked_codes: set[str] = set()
    semester = fallback
    for page in pages:
        lines = [_clean(line) for line in page.text.splitlines() if line.strip()]
        index = 0
        while index < len(lines):
            line = lines[index]
            semester = _semester_from_text(line, semester, academic_year)
            match = CODE_RE.match(line)
            if not match:
                index += 1
                continue
            code = _canonical_code(match.group(1))
            if code.startswith(('0', '978')):
                blocked_codes.add(code)
                index += 1
                continue
            if code in seen_codes or _is_blocked_code(code, blocked_codes):
                index += 1
                continue

            name = match.group(2)
            lookahead = index + 1
            non_theory = False
            while lookahead < len(lines) and lookahead <= index + 3:
                next_line = lines[lookahead]
                if CODE_RE.match(next_line):
                    break
                if NON_THEORY_RE.search(next_line):
                    non_theory = True
                    break
                if NOISE_RE.search(next_line) or not _is_valid_name(next_line):
                    break
                if len(name.split()) >= 6:
                    break
                name = f'{name} {next_line}'
                lookahead += 1
            name = _clean(_strip_column_numbers(name))
            if non_theory or not _is_valid_name(name):
                if non_theory or NON_THEORY_RE.search(name) or NOISE_RE.search(name):
                    blocked_codes.add(code)
                index = max(index + 1, lookahead)
                continue

            subjects.append(
                ParsedSubject(
                    semester=semester,
                    name=name,
                    course_code=match.group(1),
                    source='code-text',
                )
            )
            seen_codes.add(code)
            index = max(index + 1, lookahead)
    return _dedupe(subjects)


def _parse_text_subjects(
    pages: list[PageContent], fallback: str, academic_year: str
) -> list[ParsedSubject]:
    subjects: list[ParsedSubject] = []
    semester = fallback
    lines: list[str] = []
    for page in pages:
        semester = _semester_from_text(page.text, semester, academic_year)
        lines.extend(_clean(line) for line in page.text.splitlines() if line.strip())

    index = 0
    while index < len(lines):
        line = lines[index]
        semester = _semester_from_text(line, semester, academic_year)
        if NOISE_RE.search(line) or UNIT_RE.search(line):
            index += 1
            continue

        code = ''
        name = ''
        match = CODE_RE.match(line)
        if match:
            code = match.group(1)
            name = match.group(2)
            lookahead = index + 1
            while lookahead < len(lines) and lookahead <= index + 3:
                next_line = lines[lookahead]
                if CODE_RE.match(next_line) or NON_THEORY_RE.search(next_line):
                    break
                if _is_valid_name(next_line) and len(name.split()) < 8:
                    name = f'{name} {next_line}'
                lookahead += 1
            name = _strip_column_numbers(name)
        else:
            hours_match = NAME_HOURS_RE.match(line)
            if hours_match:
                name = hours_match.group(1)
            elif _is_valid_name(line):
                next_line = lines[index + 1] if index + 1 < len(lines) else ''
                next_next = lines[index + 2] if index + 2 < len(lines) else ''
                if NUMERIC_RE.match(next_line) or NUMERIC_RE.match(next_next):
                    name = line
                elif _is_valid_name(next_line) and NUMERIC_RE.match(next_next):
                    name = f'{line} {next_line}'
                    index += 1
                elif re.search(r'[&,/(\-]$', line) and _is_valid_name(next_line):
                    name = f'{line} {next_line}'
                    index += 1

        name = _clean(name)
        if _is_valid_name(name):
            semester = _semester_from_text(line, semester, academic_year)
            subjects.append(
                ParsedSubject(
                    semester=semester,
                    name=name,
                    course_code=code,
                    source='text',
                )
            )
        index += 1
    return subjects


def _dedupe(subjects: list[ParsedSubject]) -> list[ParsedSubject]:
    result: list[ParsedSubject] = []
    seen: set[tuple[str, str]] = set()
    for subject in subjects:
        key = (subject.semester, normalize_subject_name(subject.name))
        if key in seen:
            continue
        seen.add(key)
        result.append(subject)
    return result


def parse_syllabus_subjects(
    pages: list[PageContent],
    academic_year: str,
    allow_text_fallback: bool = False,
) -> list[ParsedSubject]:
    fallback = first_semester_for_year(academic_year)
    table_subjects: list[ParsedSubject] = []
    semester = fallback
    for page in pages:
        semester = _semester_from_text(page.text, semester, academic_year)
        for rows in page.tables:
            if not _is_course_structure_table(rows):
                continue
            theory_index = _find_theory_index(rows)
            parsed = _parse_table_subjects(rows, semester, theory_index, academic_year)
            if parsed:
                semester = parsed[-1].semester
                table_subjects.extend(parsed)

    code_text_subjects = _parse_code_text_subjects(pages, fallback, academic_year)
    if len(code_text_subjects) >= 3:
        subjects = code_text_subjects
    else:
        subjects = table_subjects + code_text_subjects
        if len(subjects) < 3 and allow_text_fallback:
            subjects.extend(_parse_text_subjects(pages, fallback, academic_year))

    deduped = _dedupe(subjects)
    return [subject for subject in deduped if _is_valid_name(subject.name)]
