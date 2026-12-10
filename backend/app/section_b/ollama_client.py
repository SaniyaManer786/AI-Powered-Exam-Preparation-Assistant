import json
import socket
import threading
from urllib import error, request

from ..config import Settings, get_settings


class OllamaError(RuntimeError):
    pass


# Keep at most one Ollama generation in flight across the whole process so the
# CPU model never has to allocate two compute/repack buffers at the same time.
_generation_lock = threading.Lock()


def _request_json(
    path: str, payload: dict | None, timeout: int, config: Settings
) -> dict:
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    try:
        with request.urlopen(
            request.Request(
                f'{config.ollama_host}{path}',
                data=data,
                headers=headers,
                method='POST' if payload is not None else 'GET',
            ),
            timeout=timeout,
        ) as response:
            return json.loads(response.read().decode('utf-8'))
    except error.HTTPError as exc:
        detail = exc.read().decode('utf-8', errors='ignore')[:300]
        raise OllamaError(f'Ollama returned HTTP {exc.code}. {detail}'.strip()) from exc
    except error.URLError as exc:
        reason = getattr(exc, 'reason', exc)
        raise OllamaError(
            f'Cannot connect to Ollama at {config.ollama_host}. {reason}'
        ) from exc
    except (TimeoutError, socket.timeout) as exc:
        raise OllamaError('Ollama request timed out.') from exc
    except json.JSONDecodeError as exc:
        raise OllamaError('Ollama returned an invalid response.') from exc


def _model_names(config: Settings) -> list[str]:
    data = _request_json('/api/tags', None, timeout=10, config=config)
    return [
        model.get('name', '')
        for model in data.get('models', [])
        if isinstance(model, dict) and model.get('name')
    ]


def ensure_model_available(settings: Settings | None = None) -> str:
    config = settings or get_settings()
    names = _model_names(config)
    expected = {config.ollama_model, f'{config.ollama_model}:latest'}
    if not any(name in expected for name in names):
        raise OllamaError(
            f'Model {config.ollama_model} is not installed in Ollama. '
            'Install it locally and try again; this app does not pull models automatically.'
        )
    return config.ollama_model


def generate_json(
    prompt: str,
    settings: Settings | None = None,
    options: dict | None = None,
    require_complete: bool = False,
) -> str:
    config = settings or get_settings()
    request_options = {
        'temperature': config.ollama_temperature,
        'top_p': 0.9,
        'num_ctx': config.ollama_num_ctx,
        'num_predict': config.ollama_num_predict,
    }
    if options:
        request_options.update(options)
    payload = {
        'model': config.ollama_model,
        'prompt': prompt,
        'stream': False,
        'format': 'json',
        'think': False,
        'keep_alive': config.ollama_keep_alive,
        'options': request_options,
    }
    # Serialise generation calls so only one model request is ever active.
    with _generation_lock:
        data = _request_json(
            '/api/generate', payload, timeout=config.ollama_timeout_seconds, config=config
        )
    if data.get('error'):
        raise OllamaError(str(data['error']))
    if require_complete and (data.get('done') is False or data.get('done_reason') == 'length'):
        raise OllamaError(
            'Ollama output was truncated before completion '
            f"(done={data.get('done')!r}, done_reason={data.get('done_reason')!r})."
        )
    response = data.get('response', '')
    if not isinstance(response, str) or not response.strip():
        raise OllamaError('Ollama returned an empty response.')
    return response.strip()
