import re
from dataclasses import dataclass

from ..ingestion.metadata import normalize_subject_name
from ..question_quality import extract_marks, looks_like_instruction, validate_question_text

PAGE_RE = re.compile(r'(?:^|\n)\s*---\s*Page\s+(\d+)\s*---\s*(?:\n|$)', re.I)
QUESTION_RE = re.compile(
    r'(?im)(?:(?<![\w])Q(?:uestion)?\.?\s*(?P<number>\d{1,2})\s*[\.\):-]?\s*'
    r'|^[ \t]*(?P<line_number>\d{1,2})[.)]\s*)'
    r'(?:\((?P<subpart>[a-d]|[ivx]{1,4})\)'
    r'|(?P<bare_subpart>[a-d]|[ivx]{1,4})\s*[\.\):-])?',
)
SUBPART_RE = re.compile(
    r'(?m)^[ \t]*\(?(?P<subpart>[a-d]|[ivx]{1,4})\)?\s*[\.\):-]\s+(?=\S)',
    re.I,
)
INSTRUCTION_SENTENCE_RE = re.compile(
    r'(?:all questions are compulsory|attempt (?:any|all)[^.]*|'
    r'answer (?:any|all|the following)[^.]*|instructions?:[^.]*)',
    re.I,
)
BOILERPLATE_RE = re.compile(
    r'(?:assume suitable data|neat diagrams? must be drawn|'
    r'figures? to the (?:right|left)(?:\s+side)?\s+indicate(?:\s+full)?\s*marks?|'
    r'total no\.?\s*of (?:questions|pages)|'
    r'seat no|(?<!\w)p\.?\s*t\.?\s*o\.?(?!\w)|cegp\d|static-\d|'
    r'instructions? to the candidates?|max(?:imum)?\.?\s*marks|(?:^|\s)time\s*[:.]|'
    r'answer q\.?\s*\d|solve any|attempt any|use of (?:calculator|graph)|'
    r'q\.?\s*p\.?\s*code|printed pages|all questions are compulsory)',
    re.I,
)
FOOTER_RE = re.compile(
    r'(?:seat no|(?<!\w)p\.?\s*t\.?\s*o\.?(?!\w)|cegp\d|static-\d|'
    r'total no\.?\s*of|\[?max\.?\s*marks|(?:^|\s)time\s*[:.])',
    re.I,
)


@dataclass
class ExtractedQuestion:
    question_key: str
    question_number: str
    marks: int
    original_text: str
    normalized_text: str
    page_number: int
    uncertain: bool
    warning: str


def split_pages(content: str) -> list[tuple[int, str]]:
    matches = list(PAGE_RE.finditer(content))
    if not matches:
        return [(1, content)]
    pages: list[tuple[int, str]] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(content)
        pages.append((int(match.group(1)), content[match.end():end].strip()))
    return [page for page in pages if page[1].strip()]


def _extract_marks(text: str) -> int:
    return extract_marks(text)


def _clean_text(raw: str) -> str:
    text = re.sub(r'[\ue000-\uf8ff]+', ' ', raw)
    text = re.sub(r'\s+', ' ', text).strip()
    text = re.sub(r'^[.,:;)\-\s]+', '', text)
    text = re.sub(r'\s+[.,;:]+$', '', text)
    text = re.sub(r'\s+OR\s*$', '', text, flags=re.I)
    return text.strip()


def _normalize_for_key(text: str) -> str:
    cleaned = re.sub(r'\[\s*\d{1,2}\s*(?:marks?)?\s*\]', ' ', text, flags=re.I)
    cleaned = re.sub(r'\(\s*\d{1,2}\s*(?:marks?)?\s*\)', ' ', cleaned, flags=re.I)
    cleaned = re.sub(r'\bmarks?\s*[:=]?\s*\d{1,2}\b', ' ', cleaned, flags=re.I)
    cleaned = re.sub(r'\b\d{1,2}\s*marks?\b', ' ', cleaned, flags=re.I)
    cleaned = cleaned.lower().replace('&', ' and ')
    cleaned = re.sub(r'[^a-z0-9\s-]', ' ', cleaned)
    return re.sub(r'\s+', ' ', cleaned).strip()


def extract_questions(content: str) -> list[ExtractedQuestion]:
    from .similarity import normalize_question_text

    questions: list[ExtractedQuestion] = []
    for page_number, page_text in split_pages(content):
        events: list[tuple[int, int, str, re.Match]] = []
        for match in QUESTION_RE.finditer(page_text):
            events.append((match.start(), match.end(), 'question', match))
        for match in SUBPART_RE.finditer(page_text):
            events.append((match.start(), match.end(), 'subpart', match))
        events.sort(key=lambda item: item[0])

        markers: list[tuple[int, int, str]] = []
        current_main = 0
        for start, end, kind, match in events:
            if kind == 'question':
                number = match.group('number') or match.group('line_number')
                subpart = match.group('subpart') or match.group('bare_subpart')
                if number:
                    candidate = int(number)
                    if not 1 <= candidate <= 30:
                        continue
                    current_main = candidate
                if not current_main:
                    continue
                label = str(current_main)
                if subpart:
                    label = f'{label}({subpart.lower()})'
            else:
                if not current_main:
                    continue
                label = f'{current_main}({match.group("subpart").lower()})'
            markers.append((start, end, label))
        deduped: list[tuple[int, int, str]] = []
        for marker in markers:
            if deduped and marker[0] < deduped[-1][1]:
                continue
            deduped.append(marker)

        for index, (start, end, label) in enumerate(deduped):
            block_end = deduped[index + 1][0] if index + 1 < len(deduped) else len(page_text)
            raw = FOOTER_RE.split(page_text[end:block_end], maxsplit=1)[0]
            raw = INSTRUCTION_SENTENCE_RE.sub(' ', raw)
            text = _clean_text(raw)
            if len(text) < 12:
                continue
            if looks_like_instruction(text) or BOILERPLATE_RE.search(text):
                continue
            validation = validate_question_text(text)
            if not validation.is_valid:
                continue
            warnings: list[str] = []
            uncertain = len(text) < 25
            if uncertain:
                warnings.append('Short or uncertain question text')
            marks = _extract_marks(text)
            if not marks:
                warnings.append('Marks not detected')
            normalized = normalize_question_text(text)
            key_source = f'{page_number}|{label}|{_normalize_for_key(text)}'
            questions.append(
                ExtractedQuestion(
                    question_key=normalize_subject_name(key_source),
                    question_number=label,
                    marks=marks,
                    original_text=text,
                    normalized_text=normalized,
                    page_number=page_number,
                    uncertain=uncertain,
                    warning='; '.join(warnings),
                )
            )
    return questions
