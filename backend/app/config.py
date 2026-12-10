from functools import lru_cache
from pathlib import Path
import os

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = Path(__file__).resolve().parents[2]

# Load backend/.env if present (do not override already-set env vars)
_env_file = BACKEND_DIR / ".env"
if _env_file.exists():
    try:
        from dotenv import load_dotenv
        load_dotenv(dotenv_path=_env_file, override=False)
    except Exception:
        # Manual fallback: parse simple KEY=VALUE lines
        for _line in _env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            _line = _line.strip()
            if not _line or _line.startswith("#") or "=" not in _line:
                continue
            _k, _v = _line.split("=", 1)
            _k = _k.strip()
            _v = _v.strip().strip('"').strip("'")
            if _k and _k not in os.environ:
                os.environ[_k] = _v


def _resolve_database_path(value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = BACKEND_DIR / path
    return path.resolve()


def _resolve_root_path(value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = ROOT_DIR / path
    return path.resolve()


def _positive_int(name: str, default: int) -> int:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise ValueError(f'{name} must be an integer.') from exc
    if value <= 0:
        raise ValueError(f'{name} must be greater than zero.')
    return value


def _bounded_float(name: str, default: float, low: float, high: float) -> float:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    try:
        value = float(raw_value)
    except ValueError as exc:
        raise ValueError(f'{name} must be a number.') from exc
    if not low <= value <= high:
        raise ValueError(f'{name} must be between {low} and {high}.')
    return value


class Settings:
    def __init__(self) -> None:
        self.database_path = _resolve_database_path(
            os.getenv('EXAMPREP_DB_PATH', str(ROOT_DIR / 'database' / 'examprep.db'))
        )
        raw_origins = os.getenv(
            'EXAMPREP_CORS_ORIGINS',
            'http://localhost:5173,http://127.0.0.1:5173',
        )
        self.cors_origins = [origin.strip() for origin in raw_origins.split(',') if origin.strip()]
        self.syllabus_dir = _resolve_root_path(
            os.getenv('EXAMPREP_SYLLABUS_DIR', str(ROOT_DIR / 'Syllabus'))
        )
        self.pyq_dir = _resolve_root_path(
            os.getenv('EXAMPREP_PYQ_DIR', str(ROOT_DIR / 'University Question Papers'))
        )
        self.cookie_name = os.getenv('EXAMPREP_COOKIE_NAME', 'examprep_session')
        self.session_ttl_hours = _positive_int('EXAMPREP_SESSION_TTL_HOURS', 12)
        self.remember_ttl_days = _positive_int('EXAMPREP_REMEMBER_TTL_DAYS', 30)
        self.pyq_similarity_threshold = _bounded_float(
            'EXAMPREP_SIMILARITY_THRESHOLD', 0.55, 0.0, 1.0
        )
        self.priority_high_min = _bounded_float('EXAMPREP_PRIORITY_HIGH_MIN', 20.0, 0.0, 100.0)
        self.priority_medium_min = _bounded_float('EXAMPREP_PRIORITY_MEDIUM_MIN', 10.0, 0.0, 100.0)
        self.priority_low_min = _bounded_float('EXAMPREP_PRIORITY_LOW_MIN', 0.0, 0.0, 100.0)
        if not self.priority_high_min >= self.priority_medium_min >= self.priority_low_min:
            raise ValueError(
                'Priority thresholds must satisfy High >= Medium >= Low.'
            )
        self.ollama_host = os.getenv('EXAMPREP_OLLAMA_HOST', 'http://localhost:11434').rstrip('/')
        self.ollama_model = os.getenv('EXAMPREP_OLLAMA_MODEL', 'qwen3.5:4b').strip()
        self.ollama_timeout_seconds = _positive_int('EXAMPREP_OLLAMA_TIMEOUT_SECONDS', 300)
        self.ollama_num_ctx = _positive_int('EXAMPREP_OLLAMA_NUM_CTX', 8192)
        self.ollama_num_predict = _positive_int('EXAMPREP_OLLAMA_NUM_PREDICT', 2400)
        self.ollama_temperature = _bounded_float('EXAMPREP_OLLAMA_TEMPERATURE', 0.35, 0.0, 2.0)
        self.ollama_keep_alive = os.getenv('EXAMPREP_OLLAMA_KEEP_ALIVE', '30m').strip()
        self.ollama_answer_num_ctx = _positive_int('EXAMPREP_OLLAMA_ANSWER_NUM_CTX', 3072)
        self.ollama_answer_num_batch = _positive_int('EXAMPREP_OLLAMA_ANSWER_NUM_BATCH', 128)
        # Section B uses the cloud provider by default so the large local model
        # is not forced to load on low-memory machines. Ollama stays opt-in.
        section_b_provider = (
            os.getenv('EXAMPREP_SECTION_B_PROVIDER', 'gemini') or 'gemini'
        ).strip().lower()
        self.section_b_provider = (
            section_b_provider if section_b_provider in {'gemini', 'ollama'} else 'gemini'
        )
        self.section_b_questions_per_unit = _positive_int(
            'EXAMPREP_SECTION_B_QUESTIONS_PER_UNIT', 2
        )
        self.section_b_duplicate_threshold = _bounded_float(
            'EXAMPREP_SECTION_B_DUPLICATE_THRESHOLD', 0.78, 0.0, 1.0
        )
        self.section_b_group_threshold = _bounded_float(
            'EXAMPREP_SECTION_B_GROUP_THRESHOLD', 0.58, 0.0, 1.0
        )
        self.answer_max_questions = _positive_int('EXAMPREP_ANSWER_MAX_QUESTIONS', 30)
        self.answer_context_top_k = _positive_int('EXAMPREP_ANSWER_CONTEXT_TOP_K', 4)
        self.answer_context_max_chars = _positive_int(
            'EXAMPREP_ANSWER_CONTEXT_MAX_CHARS', 1200
        )
        self.answer_context_max_total_chars = _positive_int(
            'EXAMPREP_ANSWER_CONTEXT_MAX_TOTAL_CHARS', 4800
        )
        # Answer generation provider config (default gemini). Ollama remains available.
        provider = (os.getenv('EXAMPREP_ANSWER_PROVIDER', 'gemini') or 'gemini').strip().lower()
        self.answer_provider = provider if provider in {'gemini', 'ollama'} else 'gemini'
        self.gemini_api_key = (os.getenv('GEMINI_API_KEY') or os.getenv('GOOGLE_API_KEY') or '').strip()
        self.gemini_model = (os.getenv('EXAMPREP_GEMINI_MODEL', 'gemini-3-flash-preview') or 'gemini-3-flash-preview').strip()
        self.gemini_timeout_seconds = _positive_int('EXAMPREP_GEMINI_TIMEOUT_SECONDS', 60)
        self.gemini_temperature = _bounded_float('EXAMPREP_GEMINI_TEMPERATURE', 0.3, 0.0, 2.0)
        self.gemini_max_output_tokens = _positive_int('EXAMPREP_GEMINI_MAX_OUTPUT_TOKENS', 2048)
        self.groq_api_key = (os.getenv('GROQ_API_KEY') or '').strip()
        self.groq_base_url = (
            os.getenv('GROQ_BASE_URL', 'https://api.groq.com/openai/v1')
            or 'https://api.groq.com/openai/v1'
        ).strip()
        self.groq_gpt_oss_model = (
            os.getenv('GROQ_GPT_OSS_MODEL', 'openai/gpt-oss-120b')
            or 'openai/gpt-oss-120b'
        ).strip()
        self.groq_qwen_model = (
            os.getenv('GROQ_QWEN_MODEL', 'qwen/qwen3.8-27b')
            or 'qwen/qwen3.8-27b'
        ).strip()
        self.cloudflare_api_token = (os.getenv('CLOUDFLARE_API_TOKEN') or '').strip()
        self.cloudflare_account_id = (os.getenv('CLOUDFLARE_ACCOUNT_ID') or '').strip()
        self.cloudflare_glm_model = (
            os.getenv('CLOUDFLARE_GLM_MODEL', '@cf/zai-org/glm-4.7-flash')
            or '@cf/zai-org/glm-4.7-flash'
        ).strip()


@lru_cache
def get_settings() -> Settings:
    return Settings()
