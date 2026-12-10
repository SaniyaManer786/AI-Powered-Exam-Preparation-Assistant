import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

BRANCHES = {
    'aids': ('AIDs', 'AIDs - Artificial Intelligence and Data Science'),
    'artificial intelligence and data science': (
        'AIDs',
        'AIDs - Artificial Intelligence and Data Science',
    ),
    'aiml': ('AIML', 'AIML - Artificial Intelligence and Machine Learning'),
    'artificial intelligence and machine learning': (
        'AIML',
        'AIML - Artificial Intelligence and Machine Learning',
    ),
    'civil': ('CIVIL', 'CIVIL - Civil Engineering'),
    'civil engineering': ('CIVIL', 'CIVIL - Civil Engineering'),
    'comp': ('COMP', 'COMP - Computer Engineering'),
    'computer engineering': ('COMP', 'COMP - Computer Engineering'),
    'electrical': ('ELECTRICAL', 'ELECTRICAL - Electrical Engineering'),
    'electrical engineering': ('ELECTRICAL', 'ELECTRICAL - Electrical Engineering'),
    'electronics & comp': (
        'ELECTRONICS & COMP',
        'ELECTRONICS & COMP - Electronics and Computer Engineering',
    ),
    'electronics & computer engineering': (
        'ELECTRONICS & COMP',
        'ELECTRONICS & COMP - Electronics and Computer Engineering',
    ),
    'electronics and computer engineering': (
        'ELECTRONICS & COMP',
        'ELECTRONICS & COMP - Electronics and Computer Engineering',
    ),
    'entc': ('ENTC', 'ENTC - Electronics and Telecommunication'),
    'e & tc engineering': ('ENTC', 'ENTC - Electronics and Telecommunication'),
    'e and tc engineering': ('ENTC', 'ENTC - Electronics and Telecommunication'),
    'fe': ('FE', 'FE - First Year Engineering'),
    'first year': ('FE', 'FE - First Year Engineering'),
    'first year engineering': ('FE', 'FE - First Year Engineering'),
    'it': ('IT', 'IT - Information Technology'),
    'it engineering': ('IT', 'IT - Information Technology'),
    'mech': ('MECH', 'MECH - Mechanical Engineering'),
    'mechanical engineering': ('MECH', 'MECH - Mechanical Engineering'),
    'robotics': ('ROBOTICS', 'ROBOTICS - Robotics Engineering'),
    'robotics and automation': ('ROBOTICS', 'ROBOTICS - Robotics Engineering'),
    'honors course': ('HONORS', 'HONORS - Honors Course'),
    'm.b.a': ('MBA', 'MBA - Master of Business Administration'),
    'mba': ('MBA', 'MBA - Master of Business Administration'),
}

YEAR_ALIASES = {
    'FE': 'FE',
    'FY': 'FE',
    'FIRST YEAR': 'FE',
    'FIRST YEAR ENGINEERING': 'FE',
    'SE': 'SE',
    'SY': 'SE',
    'SECOND YEAR': 'SE',
    'SECOND YEAR ENGINEERING': 'SE',
    'TE': 'TE',
    'TY': 'TE',
    'THIRD YEAR': 'TE',
    'THIRD YEAR ENGINEERING': 'TE',
    'BE': 'BE',
    'B.E': 'BE',
    'B.E.': 'BE',
    'BY': 'BE',
    'FOURTH YEAR': 'BE',
    'FOURTH YEAR ENGINEERING': 'BE',
    'ME': 'ME',
    'M.E': 'ME',
    'M.E.': 'ME',
    'M.TECH': 'M.TECH',
}

YEAR_LABELS = {
    'FE': 'FE',
    'SE': 'SE',
    'TE': 'TE',
    'BE': 'BE',
    'ME': 'ME',
    'M.TECH': 'M.TECH',
}

YEAR_SEMESTERS = {
    'FE': ['Semester 1', 'Semester 2'],
    'SE': ['Semester 3', 'Semester 4'],
    'TE': ['Semester 5', 'Semester 6'],
    'BE': ['Semester 7', 'Semester 8'],
}

PATTERN_RE = re.compile(r'(?i)(20[1-9]\d)\s*(?:[-_ ]*\s*)?(pattern|pattren|course|syllabus)?')
SEMESTER_RE = re.compile(r'(?i)\bsemester\s*[-–:]?\s*(viii|vii|vi|iv|v|iii|ii|i|[1-8])\b')
SEM_SHORT_RE = re.compile(r'(?i)^\s*sem\s*[-–]?\s*(viii|vii|vi|iv|v|iii|ii|i|[1-8])\s*$')
ROMAN_SEMESTERS = {
    'I': 'Semester 1',
    'II': 'Semester 2',
    'III': 'Semester 3',
    'IV': 'Semester 4',
    'V': 'Semester 5',
    'VI': 'Semester 6',
    'VII': 'Semester 7',
    'VIII': 'Semester 8',
}

ROMAN_INDEXES = {'i', 'ii', 'iii', 'iv', 'v', 'vi', 'vii', 'viii'}
ELECTIVE_MARKERS = {'ele', 'elective', 'electives'}
SUBJECT_STOPWORDS = {'and', 'of', 'the', 'credits', 'credit', 'total'}
HONORS_MARKERS = {'honors', 'honours'}
SUBJECT_TOKEN_GROUPS = (
    {'electrical', 'electronic', 'electronics'},
    {'physics', 'chemistry'},
    {'civil', 'mechanical', 'mechatronics', 'robotics'},
)
SUBJECT_TOKEN_EXPANSIONS = {
    'adv': ['advanced'],
    'app': ['applications'],
    'apps': ['applications'],
    'comp': ['computer'],
    'ele': ['electrical'],
    'engg': ['engineering'],
    'fund': ['fundamentals'],
    'gis': ['geographic', 'information', 'system'],
    'info': ['information'],
    'insta': ['installation'],
    'main': ['maintenance'],
    'mgt': ['management'],
    'mgmt': ['management'],
    'mis': ['management', 'information', 'system'],
    'oop': ['object', 'oriented', 'programming'],
    'prog': ['programming'],
    'sys': ['systems'],
    'tech': ['technology'],
}
SUBJECT_ALIAS_KEYS = {
    'computeraideddesignelectricalmachine': 'computeraideddesignelectrical',
    'datastructurealgorithm': 'datastructure',
    'electricalinstallationdesignconditionbasedmaintenance': 'electricalinstallation',
    'materialscienceengineeringmetallurgy': 'engineeringmaterialmetallurgy',
    'objectorientedprogrammingoop': 'objectorientedprogramming',
    'objectorientedprogrammingobjectorientedprogramming': 'objectorientedprogramming',
    'powersystemii': 'powersystem',
}


@dataclass(frozen=True)
class SourceMetadata:
    branch_id: str
    branch_label: str
    academic_year: str
    pattern: str


@dataclass(frozen=True)
class SyllabusMetadata(SourceMetadata):
    semester_scope: str


@dataclass(frozen=True)
class PyqMetadata(SourceMetadata):
    subject: str
    normalized_subject: str
    paper_label: str


def _key(value: str) -> str:
    return re.sub(r'\s+', ' ', value.strip()).lower()


def normalize_branch(folder_name: str) -> tuple[str, str]:
    key = _key(folder_name)
    if key in BRANCHES:
        return BRANCHES[key]
    branch_id = re.sub(r'[^A-Za-z0-9]+', '_', folder_name.strip()).strip('_').upper()
    return branch_id or 'UNKNOWN', folder_name.strip() or 'Unknown Branch'


def normalize_year(value: str) -> str:
    key = re.sub(r'\s+', ' ', value.strip()).upper()
    if key in YEAR_ALIASES:
        return YEAR_ALIASES[key]
    short = key.replace('.', '').replace(' ', '')
    if short in YEAR_ALIASES:
        return YEAR_ALIASES[short]
    if key.startswith('SEM'):
        return re.sub(r'\s+', '-', key)
    return value.strip().upper()


def detect_year(parts: list[str], branch_id: str) -> str:
    for part in parts:
        year = normalize_year(part)
        if year in YEAR_LABELS or year.startswith('SEM-'):
            return year
    return 'FE' if branch_id == 'FE' else ''


def detect_pattern(*values: str) -> str:
    for value in values:
        match = PATTERN_RE.search(value)
        if match:
            return f'{match.group(1)} Pattern'
    return ''


def normalize_subject_name(value: str) -> str:
    text = value.replace('&', ' and ')
    text = re.sub(r'[^A-Za-z0-9]+', ' ', text.lower())
    return re.sub(r'\s+', ' ', text).strip()


def _subject_tokens(value: str) -> list[str]:
    text = value.replace('&', ' and ')
    text = re.sub(r'[^A-Za-z0-9]+', ' ', text.lower())
    tokens = text.split()
    cleaned: list[str] = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token in ELECTIVE_MARKERS:
            next_token = tokens[index + 1] if index + 1 < len(tokens) else ''
            if next_token in ROMAN_INDEXES or next_token.isdigit():
                index += 2
                continue
            if token != 'ele':
                index += 1
                continue
        cleaned.append(token)
        index += 1
    expanded: list[str] = []
    for token in cleaned:
        expanded.extend(SUBJECT_TOKEN_EXPANSIONS.get(token, [token]))
    return [_singularize_token(token) for token in expanded]


def _singularize_token(token: str) -> str:
    if (
        len(token) > 4
        and token.endswith('s')
        and not token.endswith(('ss', 'ics', 'is', 'us'))
    ):
        return token[:-1]
    return token


def _trailing_index(tokens: list[str]) -> str:
    if tokens and (tokens[-1] in ROMAN_INDEXES or tokens[-1].isdigit()):
        return tokens[-1]
    return ''


def subject_display_key(value: str) -> str:
    return ' '.join(_subject_tokens(value))


def subject_compact_key(value: str) -> str:
    tokens = [token for token in _subject_tokens(value) if token not in SUBJECT_STOPWORDS]
    compact = ''.join(dict.fromkeys(tokens))
    return SUBJECT_ALIAS_KEYS.get(compact, compact)


def subject_match_keys(value: str) -> set[str]:
    tokens = _subject_tokens(value)
    filtered = [token for token in tokens if token not in SUBJECT_STOPWORDS]
    unique_filtered = list(dict.fromkeys(filtered))
    keys = {normalize_subject_name(value), ' '.join(tokens), ''.join(unique_filtered)}
    keys.add(''.join(sorted(set(filtered))))
    keys.add(subject_compact_key(value))
    return keys


def catalog_name_variants(value: str) -> list[str]:
    """Return alternate names for combined syllabus labels such as ``A / B``."""
    parts = [part.strip() for part in re.split(r'\s*/\s*', value) if part.strip()]
    if len(parts) <= 1:
        return [value]
    return [value, *parts]


def subject_is_honors(value: str) -> bool:
    return any(token in HONORS_MARKERS for token in _subject_tokens(value))


def subjects_have_conflicting_indexes(first: str, second: str) -> bool:
    first_index = _trailing_index(_subject_tokens(first))
    second_index = _trailing_index(_subject_tokens(second))
    return bool(first_index and second_index and first_index != second_index)


def subjects_have_conflicting_tokens(first: str, second: str) -> bool:
    first_tokens = set(_subject_tokens(first))
    second_tokens = set(_subject_tokens(second))
    for group in SUBJECT_TOKEN_GROUPS:
        first_group_tokens = first_tokens.intersection(group)
        second_group_tokens = second_tokens.intersection(group)
        if first_group_tokens and second_group_tokens and first_group_tokens != second_group_tokens:
            return True
    return False


def subject_similarity(first: str, second: str) -> float:
    return SequenceMatcher(None, subject_display_key(first), subject_display_key(second)).ratio()


def match_subject_name(source_subject: str, catalog_names: list[str]) -> str | None:
    source_keys = subject_match_keys(source_subject)
    exact_matches = [
        name for name in catalog_names
        if source_keys.intersection(subject_match_keys(name))
    ]
    if exact_matches:
        return max(exact_matches, key=lambda name: subject_similarity(source_subject, name))

    variant_matches: list[tuple[float, str]] = []
    for name in catalog_names:
        for variant in catalog_name_variants(name):
            if variant == name:
                continue
            if source_keys.intersection(subject_match_keys(variant)):
                variant_matches.append((subject_similarity(source_subject, variant), name))
    if variant_matches:
        variant_matches.sort(reverse=True)
        return variant_matches[0][1]

    candidates: list[tuple[float, str]] = []
    for name in catalog_names:
        if subject_is_honors(source_subject) != subject_is_honors(name):
            continue
        if subjects_have_conflicting_indexes(source_subject, name):
            continue
        if subjects_have_conflicting_tokens(source_subject, name):
            continue
        score = subject_similarity(source_subject, name)
        if score >= 0.90:
            candidates.append((score, name))
    candidates.sort(reverse=True)
    if not candidates:
        return None
    if len(candidates) > 1 and candidates[0][0] - candidates[1][0] < 0.02:
        return None
    return candidates[0][1]


def normalize_semester(value: str | None) -> str:
    if value is None:
        return ''
    key = value.strip().upper()
    if key in ROMAN_SEMESTERS:
        return ROMAN_SEMESTERS[key]
    if key.isdigit() and 1 <= int(key) <= 8:
        return f'Semester {int(key)}'
    return ''


def first_semester_for_year(year: str) -> str:
    return YEAR_SEMESTERS.get(year, ['Semester 1'])[0]


def parse_syllabus_metadata(path: Path, root: Path) -> SyllabusMetadata:
    relative = path.relative_to(root)
    parts = list(relative.parts[:-1])
    branch_id, branch_label = normalize_branch(parts[0] if parts else root.name)
    year = detect_year(parts[1:], branch_id)
    if not year:
        year = 'FE' if branch_id == 'FE' else ''
    pattern = detect_pattern(path.stem, *parts)
    semester_scope = ', '.join(YEAR_SEMESTERS.get(year, []))
    return SyllabusMetadata(
        branch_id=branch_id,
        branch_label=branch_label,
        academic_year=year,
        pattern=pattern,
        semester_scope=semester_scope,
    )


def parse_pyq_metadata(path: Path, root: Path) -> PyqMetadata:
    relative = path.relative_to(root)
    parts = list(relative.parts[:-1])
    branch_id, branch_label = normalize_branch(parts[0] if parts else root.name)
    year = detect_year(parts[1:], branch_id)
    pattern = detect_pattern(*parts)
    subject = parts[-1].strip() if len(parts) > 1 else ''
    return PyqMetadata(
        branch_id=branch_id,
        branch_label=branch_label,
        academic_year=year,
        pattern=pattern,
        subject=subject,
        normalized_subject=normalize_subject_name(subject),
        paper_label=path.stem.strip(),
    )
