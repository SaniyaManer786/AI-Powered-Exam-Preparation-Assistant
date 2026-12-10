import re
from difflib import SequenceMatcher

STOPWORDS = {
    'a', 'an', 'and', 'any', 'are', 'as', 'at', 'be', 'by', 'briefly', 'detail',
    'details', 'diagram', 'diagrams', 'example', 'examples', 'for', 'from', 'give',
    'given', 'in', 'is', 'its', 'list', 'marks', 'mention', 'neat', 'of', 'on',
    'or', 'question', 'questions', 'short', 'suitable', 'that', 'the', 'their',
    'this', 'to', 'use', 'using', 'was', 'were', 'what', 'with', 'write',
}
VERB_REPLACEMENTS = (
    (r'\b(?:describe|discuss|elaborate|explain|write about)\b', 'explain'),
    (r'\b(?:differentiate|distinguish|compare)\b', 'compare'),
    (r'\b(?:enumerate|enlist|state)\b', 'list'),
    (r'\b(?:define|what is|what are)\b', 'define'),
)


def _stem(token: str) -> str:
    if len(token) > 5 and token.endswith('es'):
        return token[:-2]
    if len(token) > 4 and token.endswith('s'):
        return token[:-1]
    if len(token) > 5 and token.endswith('e'):
        return token[:-1]
    return token


def normalize_question_text(text: str) -> str:
    cleaned = text.lower().replace('&', ' and ')
    cleaned = re.sub(r'\[\s*\d{1,2}\s*(?:marks?)?\s*\]', ' ', cleaned)
    cleaned = re.sub(r'\(\s*\d{1,2}\s*(?:marks?)?\s*\)', ' ', cleaned)
    cleaned = re.sub(r'\bmarks?\s*[:=]?\s*\d{1,2}\b', ' ', cleaned)
    cleaned = re.sub(r'\b\d{1,2}\s*marks?\b', ' ', cleaned)
    cleaned = re.sub(r'[^a-z0-9\s]', ' ', cleaned)
    for pattern, replacement in VERB_REPLACEMENTS:
        cleaned = re.sub(pattern, replacement, cleaned)
    tokens = [
        _stem(token)
        for token in cleaned.split()
        if len(token) > 2 and token not in STOPWORDS
    ]
    return ' '.join(sorted(set(tokens)))


def similarity_score(first: str, second: str) -> float:
    first_tokens = set(first.split())
    second_tokens = set(second.split())
    if not first_tokens or not second_tokens:
        return 0.0
    union = first_tokens | second_tokens
    jaccard = len(first_tokens & second_tokens) / len(union)
    sequence = SequenceMatcher(None, first, second).ratio()
    return round(0.7 * jaccard + 0.3 * sequence, 4)


