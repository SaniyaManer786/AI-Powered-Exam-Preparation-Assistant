from __future__ import annotations

import json
import logging
import socket
import time
from dataclasses import dataclass
from urllib import error, request

from ..config import Settings, get_settings
from .gemini_client import GeminiError, generate_json_gemini

logger = logging.getLogger(__name__)

_PROVIDER_TIMEOUT_SECONDS = 60
_MAX_ATTEMPTS = 2
_RETRY_DELAY_SECONDS = 0.5
_USER_AGENT = 'ExamPrep/1.0'

PROVIDER_LABELS = {
    'gemini': 'Gemini Flash',
    'groq_gpt_oss': 'Groq GPT-OSS 120B',
    'groq_qwen': 'Groq Qwen 3.8 27B',
    'cloudflare_glm': 'Cloudflare GLM-4.7 Flash',
    'ollama': 'Ollama (local Qwen)',
}


class ProviderError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        provider: str,
        model: str,
        status_code: int | None = None,
        retryable: bool = False,
        skip_same_provider: bool = False,
        detail: str = '',
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.model = model
        self.status_code = status_code
        self.retryable = retryable
        self.skip_same_provider = skip_same_provider
        self.detail = detail


@dataclass
class ProviderResponse:
    text: str
    provider: str
    model: str


def _strip_fences(text: str) -> str:
    raw = (text or '').strip()
    if raw.startswith('```'):
        lines = raw.splitlines()
        if lines and lines[0].strip().startswith('```'):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith('```'):
            lines = lines[:-1]
        raw = '\n'.join(lines).strip()
    return raw


def _error_message(body: str) -> str:
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        return body[:300]
    if isinstance(data, dict):
        error_data = data.get('error')
        if isinstance(error_data, dict):
            return str(error_data.get('message') or '')
        if isinstance(error_data, str):
            return error_data
        errors = data.get('errors')
        if isinstance(errors, list) and errors:
            first = errors[0]
            if isinstance(first, dict):
                return str(first.get('message') or '')
    return ''


def _http_error(provider: str, model: str, status: int, body: str) -> ProviderError:
    message = _error_message(body)
    lower = message.lower()
    if status == 429:
        skip = False
        if provider.startswith('groq'):
            skip = any(
                key in lower
                for key in (
                    'insufficient_quota',
                    'billing',
                    'credit',
                    'payment',
                    'account quota',
                    'organization quota',
                    'account suspended',
                    'account deactivated',
                )
            )
        return ProviderError(
            'Provider quota or rate limit reached.',
            provider=provider,
            model=model,
            status_code=status,
            retryable=True,
            skip_same_provider=skip,
            detail=message[:300],
        )
    if 500 <= status < 600:
        return ProviderError(
            'Provider is temporarily unavailable.',
            provider=provider,
            model=model,
            status_code=status,
            retryable=True,
            skip_same_provider=provider.startswith('groq'),
            detail=message[:300],
        )
    if status == 408:
        return ProviderError(
            'Provider request timed out.',
            provider=provider,
            model=model,
            status_code=status,
            retryable=True,
            skip_same_provider=provider.startswith('groq'),
            detail=message[:300],
        )
    return ProviderError(
        f'Provider rejected the request (HTTP {status}).',
        provider=provider,
        model=model,
        status_code=status,
        retryable=False,
        detail=message[:300],
    )


def _post_json(
    url: str,
    payload: dict,
    headers: dict,
    *,
    provider: str,
    model: str,
) -> dict:
    data = json.dumps(payload).encode('utf-8')
    request_headers = {'User-Agent': _USER_AGENT, **headers}
    try:
        with request.urlopen(
            request.Request(
                url, data=data, headers=request_headers, method='POST'
            ),
            timeout=_PROVIDER_TIMEOUT_SECONDS,
        ) as response:
            body = response.read().decode('utf-8', errors='ignore')
    except error.HTTPError as exc:
        body = exc.read().decode('utf-8', errors='ignore')
        raise _http_error(provider, model, exc.code, body) from exc
    except (TimeoutError, socket.timeout) as exc:
        raise ProviderError(
            'Provider request timed out.',
            provider=provider,
            model=model,
            retryable=True,
            skip_same_provider=provider.startswith('groq'),
        ) from exc
    except error.URLError as exc:
        raise ProviderError(
            'Provider connection failed.',
            provider=provider,
            model=model,
            retryable=True,
            skip_same_provider=provider.startswith('groq'),
            detail=str(getattr(exc, 'reason', exc))[:300],
        ) from exc
    try:
        return json.loads(body)
    except json.JSONDecodeError as exc:
        raise ProviderError(
            'Provider returned an invalid response.',
            provider=provider,
            model=model,
            retryable=True,
            skip_same_provider=provider.startswith('groq'),
        ) from exc


def _retry(call, provider: str, model: str):
    last_error: ProviderError | None = None
    for attempt in range(_MAX_ATTEMPTS):
        try:
            return call()
        except ProviderError as exc:
            last_error = exc
            if (
                not exc.retryable
                or exc.status_code == 429
                or attempt == _MAX_ATTEMPTS - 1
            ):
                raise
            time.sleep(_RETRY_DELAY_SECONDS * (attempt + 1))
    if last_error is not None:
        raise last_error
    raise ProviderError(
        'Provider failed.', provider=provider, model=model, retryable=True
    )


def _classify_gemini_error(exc: GeminiError, model: str) -> ProviderError:
    message = str(exc)
    lower = message.lower()
    status: int | None = None
    for code in (400, 401, 403, 404, 408, 429, 500, 502, 503, 504):
        if str(code) in message:
            status = code
            break
    if 'resource_exhausted' in lower or 'quota' in lower or 'rate limit' in lower:
        status = 429
    retryable = False
    if status in (408, 429) or (status is not None and 500 <= status < 600):
        retryable = True
    if any(
        key in lower
        for key in (
            'timeout',
            'timed out',
            'temporarily',
            'overloaded',
            'unavailable',
            'connection',
            'network',
            'ssl',
            'dns',
            'empty response',
        )
    ):
        retryable = True
    if status in (400, 401, 403, 404):
        retryable = False
    if 'not configured' in lower or 'not installed' in lower or 'truncated' in lower:
        retryable = False
    return ProviderError(
        'Gemini provider failed.',
        provider='gemini',
        model=model,
        status_code=status,
        retryable=retryable,
        detail=message[:300],
    )


def _call_gemini(prompt: str, settings: Settings) -> str:
    def _do() -> str:
        try:
            return generate_json_gemini(prompt, settings)
        except GeminiError as exc:
            raise _classify_gemini_error(exc, settings.gemini_model) from exc

    return _retry(_do, 'gemini', settings.gemini_model)


def _groq_text(data: dict, provider: str, model: str) -> tuple[str, str]:
    if data.get('error'):
        message = str((data.get('error') or {}).get('message') or '').lower()
        if 'rate limit' in message or 'quota' in message or '429' in message:
            raise ProviderError(
                'Provider quota or rate limit reached.',
                provider=provider,
                model=model,
                status_code=429,
                retryable=True,
            )
        if any(
            key in message
            for key in ('server', 'overloaded', 'temporarily', 'timeout', 'unavailable')
        ):
            raise ProviderError(
                'Provider is temporarily unavailable.',
                provider=provider,
                model=model,
                retryable=True,
                skip_same_provider=provider.startswith('groq'),
                detail=message[:300],
            )
        raise ProviderError(
            'Provider rejected the request.',
            provider=provider,
            model=model,
            retryable=False,
            detail=message[:300],
        )
    choices = data.get('choices') or []
    if not choices:
        raise ProviderError(
            'Provider returned an empty response.',
            provider=provider,
            model=model,
            retryable=True,
        )
    choice = choices[0] or {}
    message_data = choice.get('message') or {}
    content = message_data.get('content')
    if isinstance(content, list):
        content = ''.join(
            str(part.get('text') or '')
            for part in content
            if isinstance(part, dict)
        )
    text = (content or '').strip()
    finish_reason = str(choice.get('finish_reason') or '')
    return text, finish_reason


def generate_json_groq(
    prompt: str,
    settings: Settings | None = None,
    *,
    model: str,
    max_tokens: int,
    temperature: float,
    provider: str,
) -> str:
    cfg = settings or get_settings()
    if not cfg.groq_api_key:
        raise ProviderError(
            'Groq is not configured.',
            provider=provider,
            model=model,
            retryable=False,
        )

    base_url = (cfg.groq_base_url or 'https://api.groq.com/openai/v1').rstrip('/')
    url = f'{base_url}/chat/completions'
    headers = {
        'Authorization': f'Bearer {cfg.groq_api_key}',
        'Content-Type': 'application/json',
    }
    tokens = min(max(int(max_tokens or 1024), 512), 8192)
    use_json_mode = True

    def _request() -> str:
        payload = {
            'model': model,
            'messages': [
                {
                    'role': 'system',
                    'content': (
                        'Return only a valid JSON object. Do not add markdown fences '
                        'or text outside the JSON object.'
                    ),
                },
                {'role': 'user', 'content': prompt},
            ],
            'temperature': float(temperature),
            'max_tokens': tokens,
            'stream': False,
        }
        if use_json_mode:
            payload['response_format'] = {'type': 'json_object'}
        data = _post_json(url, payload, headers, provider=provider, model=model)
        text, finish_reason = _groq_text(data, provider, model)
        if finish_reason == 'length':
            return ''
        if not text:
            raise ProviderError(
                'Provider returned an empty response.',
                provider=provider,
                model=model,
                retryable=True,
            )
        return _strip_fences(text)

    def _do() -> str:
        nonlocal use_json_mode
        try:
            return _request()
        except ProviderError as exc:
            if use_json_mode and exc.status_code == 400 and (
                'response_format' in exc.detail.lower()
                or 'json' in exc.detail.lower()
            ):
                use_json_mode = False
                return _request()
            raise

    for attempt in range(_MAX_ATTEMPTS):
        text = _retry(_do, provider, model)
        if text:
            return text
        if attempt == _MAX_ATTEMPTS - 1:
            break
        tokens = min(max(tokens * 2, 1024), 16384)

    raise ProviderError(
        'Provider output was truncated before the JSON answer was complete.',
        provider=provider,
        model=model,
        retryable=False,
    )


def _cloudflare_text(data: dict, provider: str, model: str) -> tuple[str, str]:
    result = data.get('result')
    finish_reason = ''
    if isinstance(result, str):
        text = result
    elif isinstance(result, dict):
        finish_reason = str(result.get('finish_reason') or '')
        response_value = result.get('response')
        if isinstance(response_value, str):
            text = response_value
        elif isinstance(response_value, (dict, list)):
            text = json.dumps(response_value, ensure_ascii=False)
        elif result.get('choices'):
            text, finish_reason = _groq_text(
                {'choices': result.get('choices')}, provider, model
            )
        else:
            text = json.dumps(result, ensure_ascii=False)
    else:
        text = ''
    if data.get('success') is False or not text.strip():
        errors = data.get('errors') or []
        message = ' '.join(
            str(item.get('message') or '')
            for item in errors
            if isinstance(item, dict)
        ).lower()
        if 'rate limit' in message or 'quota' in message or '429' in message:
            raise ProviderError(
                'Provider quota or rate limit reached.',
                provider=provider,
                model=model,
                status_code=429,
                retryable=True,
            )
        if any(
            key in message
            for key in ('authentication', 'authorization', 'permission', 'invalid token')
        ):
            raise ProviderError(
                'Provider rejected the credentials.',
                provider=provider,
                model=model,
                retryable=False,
            )
        raise ProviderError(
            'Provider returned an empty response.',
            provider=provider,
            model=model,
            retryable=True,
        )
    return _strip_fences(text), finish_reason


def generate_json_cloudflare(
    prompt: str,
    settings: Settings | None = None,
    *,
    max_tokens: int,
    temperature: float,
) -> str:
    cfg = settings or get_settings()
    model = cfg.cloudflare_glm_model
    if not cfg.cloudflare_api_token or not cfg.cloudflare_account_id:
        raise ProviderError(
            'Cloudflare is not configured.',
            provider='cloudflare_glm',
            model=model,
            retryable=False,
        )

    url = (
        'https://api.cloudflare.com/client/v4/accounts/'
        f'{cfg.cloudflare_account_id}/ai/run/{model}'
    )
    headers = {
        'Authorization': f'Bearer {cfg.cloudflare_api_token}',
        'Content-Type': 'application/json',
    }
    tokens = min(max(int(max_tokens or 1024), 512), 8192)

    def _request() -> str:
        payload = {
            'messages': [
                {
                    'role': 'system',
                    'content': (
                        'Return only a valid JSON object. Do not add markdown fences '
                        'or text outside the JSON object.'
                    ),
                },
                {'role': 'user', 'content': prompt},
            ],
            'temperature': float(temperature),
            'max_tokens': tokens,
        }
        data = _post_json(
            url, payload, headers, provider='cloudflare_glm', model=model
        )
        text, finish_reason = _cloudflare_text(data, 'cloudflare_glm', model)
        if finish_reason == 'length':
            return ''
        return text

    def _do() -> str:
        return _request()

    for attempt in range(_MAX_ATTEMPTS):
        text = _retry(_do, 'cloudflare_glm', model)
        if text:
            return text
        if attempt == _MAX_ATTEMPTS - 1:
            break
        tokens = min(max(tokens * 2, 1024), 16384)

    raise ProviderError(
        'Provider output was truncated before the JSON answer was complete.',
        provider='cloudflare_glm',
        model=model,
        retryable=False,
    )


def generate_json_with_fallback(
    prompt: str,
    settings: Settings | None = None,
    *,
    max_tokens: int,
    temperature: float,
) -> ProviderResponse:
    cfg = settings or get_settings()
    retryable_errors: list[ProviderError] = []

    if cfg.gemini_api_key:
        try:
            text = _call_gemini(prompt, cfg)
            return ProviderResponse(text, 'Gemini Flash', cfg.gemini_model)
        except ProviderError as exc:
            if not exc.retryable:
                raise
            retryable_errors.append(exc)
            logger.warning(
                'Provider Gemini failed (%s); trying Groq.', exc.status_code or 'error'
            )

    groq_skip = not bool(cfg.groq_api_key)
    if not groq_skip:
        try:
            text = generate_json_groq(
                prompt,
                cfg,
                model=cfg.groq_gpt_oss_model,
                max_tokens=max_tokens,
                temperature=temperature,
                provider='groq_gpt_oss',
            )
            return ProviderResponse(
                text, PROVIDER_LABELS['groq_gpt_oss'], cfg.groq_gpt_oss_model
            )
        except ProviderError as exc:
            if not exc.retryable:
                raise
            retryable_errors.append(exc)
            groq_skip = exc.skip_same_provider
            logger.warning(
                'Provider Groq GPT-OSS failed (%s)%s.',
                exc.status_code or 'error',
                '; skipping Qwen' if groq_skip else '; trying Groq Qwen',
            )

    if not groq_skip:
        try:
            text = generate_json_groq(
                prompt,
                cfg,
                model=cfg.groq_qwen_model,
                max_tokens=max_tokens,
                temperature=temperature,
                provider='groq_qwen',
            )
            return ProviderResponse(
                text, PROVIDER_LABELS['groq_qwen'], cfg.groq_qwen_model
            )
        except ProviderError as exc:
            if not exc.retryable:
                raise
            retryable_errors.append(exc)
            logger.warning(
                'Provider Groq Qwen failed (%s); trying Cloudflare.',
                exc.status_code or 'error',
            )

    if cfg.cloudflare_api_token and cfg.cloudflare_account_id:
        try:
            text = generate_json_cloudflare(
                prompt,
                cfg,
                max_tokens=max_tokens,
                temperature=temperature,
            )
            return ProviderResponse(
                text, PROVIDER_LABELS['cloudflare_glm'], cfg.cloudflare_glm_model
            )
        except ProviderError as exc:
            if not exc.retryable:
                raise
            retryable_errors.append(exc)
            logger.warning(
                'Provider Cloudflare failed (%s); no providers left.',
                exc.status_code or 'error',
            )

    if retryable_errors:
        raise ProviderError(
            'All configured AI providers are temporarily unavailable.',
            provider='multi',
            model='',
            retryable=True,
        )
    raise ProviderError(
        'No AI providers are configured.',
        provider='multi',
        model='',
        retryable=False,
    )
