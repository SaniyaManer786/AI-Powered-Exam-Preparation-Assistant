import re
from dataclasses import dataclass

MARKS_PATTERNS = (
    re.compile(r"\[\s*(\d{1,2})\s*(?:marks?)?\s*\]", re.I),
    re.compile(r"\(\s*(\d{1,2})\s*(?:marks?)?\s*\)", re.I),
    re.compile(r"\bmarks?\s*[:=]?\s*(\d{1,2})\b", re.I),
    re.compile(r"\b(\d{1,2})\s*marks?\b", re.I),
)

INSTRUCTION_START_RE = re.compile(
    r"^(?:\s*(?:note|instructions?)\s*[:.-]?\s*)?"
    r"(?:"
    r"all questions (?:are )?compulsory"
    r"|attempt (?:any|all)(?:\s+\w+){0,8}"
    r"|answer (?:any|all|the following)(?:\s+\w+){0,10}"
    r"|solve (?:any|all)(?:\s+\w+){0,8}"
    r"|figures? to the (?:right|left)(?:\s+side)?\s+indicate(?:\s+full)?\s+marks?"
    r"|maximum marks?"
    r"|max\.?\s*marks?"
    r"|time\s*[:=-]"
    r"|duration\s*[:=-]"
    r"|section\s*[a-z0-9]+\s*[-:]"
    r"|question paper"
    r"|instructions? to the candidates?"
    r"|use of (?:calculator|graph|logarithmic)"
    r"|draw neat (?:diagram|diagrams|sketch|sketches)"
    r"|assume suitable data"
    r"|neat diagrams? must be drawn"
    r"|total no\.?\s*of (?:questions|pages)"
    r"|seat no\b"
    r")\b",
    re.I,
)

ADMIN_LINE_RE = re.compile(
    r"^(?:"
    r"total no\.?\s*of (?:questions|pages)"
    r"|seat no\b"
    r"|q\.?\s*p\.?\s*code\b"
    r"|p\.?\s*t\.?\s*o\b"
    r"|cegp\d+\b"
    r"|static-\d+\b"
    r"|time\s*[:=-].*"
    r"|max(?:imum)?\.?\s*marks?\s*[:=-]?.*"
    r"|(?:sem|semester)\s*[-:]?\s*[ivx0-9]+"
    r"|page\s*\d+\s*(?:of\s*\d+)?"
    r")$",
    re.I,
)

# Lines that are clearly not standalone questions (option/heading fragments).
FRAGMENT_RE = re.compile(
    r"^(?:[a-d]|[ivx]{1,4})\s*[\).:-]\s*$",
    re.I,
)

QUESTION_CUE_RE = re.compile(
    r"\b(?:"
    r"explain|define|describe|discuss|differentiate|compare|state|write|list|"
    r"illustrate|derive|solve|calculate|find|determine|prove|show|draw|"
    r"construct|design|implement|apply|evaluate|analyze|analyse|justify|"
    r"elaborate|outline|classify|give|mention|what|why|how|when|where|which|"
    r"note on|short note|expand"
    r")\b",
    re.I,
)

CONCEPT_NOUN_RE = re.compile(
    r"\b(?:"
    r"architecture|algorithm|model|method|technique|process|system|network|"
    r"layer|function|equation|formula|matrix|vector|graph|tree|search|"
    r"learning|classification|regression|clustering|optimization|database|"
    r"protocol|compiler|parser|memory|scheduling|deadlock|normalization|"
    r"indexing|transaction|encryption|authentication|cnn|rnn|lstm|gan|svm|"
    r"nlp|bert|transformer|attention|backpropagation|gradient|activation|"
    r"overfitting|regularization|bayes|markov|hmm|pagerank|tfidf|tokenization|"
    r"stemming|lemmatization|similarity|retrieval|index|crawler|ontology|"
    r"application|advantage|disadvantage|difference|feature|property|"
    r"characteristic|component|working|principle|example|diagram|types?"
    r")\b",
    re.I,
)

DEFAULT_MARKS = 5
DEFAULT_MARKS_REASON = 'Marks not detected; default 5 marks applied for generation.'
MIN_MARKS = 1
MAX_MARKS = 20


@dataclass(frozen=True)
class QuestionValidation:
    is_valid: bool
    reason: str
    cleaned_text: str


@dataclass(frozen=True)
class MarksResolution:
    original_marks: int | None
    effective_marks: int
    marks_source: str
    default_applied: bool


def _clean_spaces(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "")).strip()


def _strip_marks(text: str) -> str:
    cleaned = text
    for pattern in MARKS_PATTERNS:
        cleaned = pattern.sub(" ", cleaned)
    return _clean_spaces(cleaned.strip(" -:;,"))


def parse_marks_value(value: object) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        marks = value
    elif isinstance(value, float):
        if not value.is_integer():
            return None
        marks = int(value)
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if re.fullmatch(r"\d{1,2}", text):
            marks = int(text)
        else:
            extracted = extract_marks(text)
            if not extracted:
                return None
            marks = extracted
    else:
        return None
    if MIN_MARKS <= marks <= MAX_MARKS:
        return marks
    return None


def extract_marks(text: str) -> int:
    for pattern in MARKS_PATTERNS:
        match = pattern.search(text or "")
        if match:
            parsed = parse_marks_value(match.group(1))
            if parsed is not None:
                return parsed
    return 0


def looks_like_instruction(text: str) -> bool:
    cleaned = _clean_spaces(text)
    if not cleaned:
        return False
    lowered = cleaned.lower()
    if ADMIN_LINE_RE.match(cleaned):
        return True
    if INSTRUCTION_START_RE.match(lowered):
        # Avoid false-positive on rare "Explain..." that somehow starts oddly; cues win.
        body = _strip_marks(cleaned)
        if QUESTION_CUE_RE.search(body) and "?" in body:
            return False
        # "Figures to the right..." / "Attempt any..." / "Max Marks..." etc.
        return True
    # Common paper headings that are short and not conceptual.
    if re.fullmatch(r"(?:section|part)\s*[a-zivx0-9]+", lowered):
        return True
    if re.fullmatch(r"(?:time|duration|max(?:imum)? marks?)\s*[:=-]?\s*\d+\s*(?:hours?|hrs?|marks?)?", lowered):
        return True
    return False


def validate_question_text(text: str) -> QuestionValidation:
    cleaned = _clean_spaces(text)
    if not cleaned:
        return QuestionValidation(False, "Empty text", cleaned)
    if looks_like_instruction(cleaned):
        return QuestionValidation(False, "Instruction/admin text", cleaned)

    body = _strip_marks(cleaned)
    if not body:
        return QuestionValidation(False, "No question content after marks removal", cleaned)
    if FRAGMENT_RE.fullmatch(body):
        return QuestionValidation(False, "Fragment", cleaned)
    if ADMIN_LINE_RE.match(body):
        return QuestionValidation(False, "Administrative line", cleaned)

    letters = re.findall(r"[A-Za-z]", body)
    words = re.findall(r"[A-Za-z][A-Za-z0-9-]*", body)
    if len(letters) < 8 or len(words) < 2:
        return QuestionValidation(False, "Too little textual content", cleaned)

    lowered = body.lower()
    if INSTRUCTION_START_RE.match(lowered):
        return QuestionValidation(False, "Instruction/admin text", cleaned)

    # Contextual acceptance: a real question usually has an interrogative/cue,
    # a question mark, or enough conceptual content to be an answerable prompt.
    has_qmark = "?" in body
    has_cue = bool(QUESTION_CUE_RE.search(body))
    has_concept = bool(CONCEPT_NOUN_RE.search(body))
    long_enough = len(words) >= 5
    has_sentence_punct = body.endswith((".", ":"))

    if has_qmark or has_cue:
        return QuestionValidation(True, "", cleaned)
    if has_concept and (long_enough or has_sentence_punct or len(words) >= 2):
        # Concept-noun prompts like "Part-of-Speech Tagger." / "Request module and beautiful soup library."
        # can be legitimate short-note/list prompts in PYQs.
        return QuestionValidation(True, "", cleaned)
    # Accept longer academic prompts that may be phrased as statements.
    if len(words) >= 8 and len(letters) >= 25:
        return QuestionValidation(True, "", cleaned)

    return QuestionValidation(False, "Not a clear question prompt", cleaned)


def resolve_marks(value: object) -> MarksResolution:
    original = parse_marks_value(value)
    if original is not None:
        return MarksResolution(original, original, "actual", False)
    return MarksResolution(None, DEFAULT_MARKS, "default", True)


def question_display_marks(*, effective_marks: int | None = None, marks_source: str | None = None, marks: int | None = None) -> str:
    effective = int(effective_marks if effective_marks is not None else (marks or 0))
    if marks_source == "default":
        return f"Default: {effective} Marks"
    return f"{effective} Marks"
