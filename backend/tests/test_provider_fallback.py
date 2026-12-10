import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.answer_generation import service
from app.answer_generation.gemini_client import GeminiError
from app.answer_generation.provider_client import (
    ProviderError,
    _post_json,
    generate_json_with_fallback,
)

PROMPT = 'Return a tiny JSON object.'
GPT_MODEL = 'openai/gpt-oss-120b'
QWEN_MODEL = 'qwen/qwen3.8-27b'
CLOUDFLARE_MODEL = '@cf/zai-org/glm-4.7-flash'


def provider_settings(**overrides) -> SimpleNamespace:
    values = {
        'gemini_api_key': 'test-gemini-key',
        'gemini_model': 'gemini-test-model',
        'groq_api_key': 'test-groq-key',
        'groq_base_url': 'https://api.groq.com/openai/v1',
        'groq_gpt_oss_model': GPT_MODEL,
        'groq_qwen_model': QWEN_MODEL,
        'cloudflare_api_token': 'test-cloudflare-token',
        'cloudflare_account_id': 'test-account',
        'cloudflare_glm_model': CLOUDFLARE_MODEL,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def groq_response(text: str = '{"ok": true}') -> dict:
    return {
        'choices': [
            {
                'message': {'content': text},
                'finish_reason': 'stop',
            }
        ]
    }


def cloudflare_response(text: str = '{"ok": true}') -> dict:
    return {'success': True, 'result': {'response': text}}


def groq_error(model: str, provider: str, *, skip: bool = False) -> ProviderError:
    return ProviderError(
        'Provider quota or rate limit reached.',
        provider=provider,
        model=model,
        status_code=429,
        retryable=True,
        skip_same_provider=skip,
    )


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def read(self) -> bytes:
        return self.body


class ProviderFallbackTests(unittest.TestCase):
    def test_http_requests_include_user_agent(self):
        with patch(
            'app.answer_generation.provider_client.request.urlopen',
            return_value=FakeResponse(b'{"ok": true}'),
        ) as urlopen:
            data = _post_json(
                'https://example.test',
                {'ok': True},
                {'Content-Type': 'application/json'},
                provider='test',
                model='test-model',
            )

        self.assertEqual(data, {'ok': True})
        req = urlopen.call_args.args[0]
        self.assertEqual(req.get_header('User-agent'), 'ExamPrep/1.0')

    def test_gemini_success_stops_fallback(self):
        settings = provider_settings()
        with (
            patch(
                'app.answer_generation.provider_client.generate_json_gemini',
                return_value='{"provider": "gemini"}',
            ) as gemini,
            patch(
                'app.answer_generation.provider_client._post_json'
            ) as post,
        ):
            result = generate_json_with_fallback(
                PROMPT, settings, max_tokens=512, temperature=0.2
            )

        self.assertEqual(result.provider, 'Gemini Flash')
        self.assertEqual(result.model, 'gemini-test-model')
        gemini.assert_called_once()
        post.assert_not_called()

    def test_gemini_429_falls_back_to_groq_gpt_oss(self):
        settings = provider_settings()
        with (
            patch(
                'app.answer_generation.provider_client.generate_json_gemini',
                side_effect=GeminiError('Gemini API error: 429 RESOURCE_EXHAUSTED'),
            ),
            patch(
                'app.answer_generation.provider_client._post_json',
                return_value=groq_response(),
            ) as post,
        ):
            result = generate_json_with_fallback(
                PROMPT, settings, max_tokens=512, temperature=0.2
            )

        self.assertEqual(result.provider, 'Groq GPT-OSS 120B')
        self.assertEqual(result.model, GPT_MODEL)
        self.assertEqual(post.call_args.kwargs['model'], GPT_MODEL)

    def test_groq_model_429_falls_back_to_qwen(self):
        settings = provider_settings()
        calls = []

        def post_side_effect(*args, **kwargs):
            calls.append(kwargs['model'])
            if kwargs['model'] == GPT_MODEL:
                raise groq_error(GPT_MODEL, 'groq_gpt_oss')
            return groq_response('{"provider": "qwen"}')

        with (
            patch(
                'app.answer_generation.provider_client.generate_json_gemini',
                side_effect=GeminiError('Gemini API error: 429 RESOURCE_EXHAUSTED'),
            ),
            patch(
                'app.answer_generation.provider_client._post_json',
                side_effect=post_side_effect,
            ),
        ):
            result = generate_json_with_fallback(
                PROMPT, settings, max_tokens=512, temperature=0.2
            )

        self.assertEqual(calls, [GPT_MODEL, QWEN_MODEL])
        self.assertEqual(result.provider, 'Groq Qwen 3.8 27B')
        self.assertEqual(result.model, QWEN_MODEL)

    def test_groq_account_quota_skips_qwen_and_uses_cloudflare(self):
        settings = provider_settings()
        calls = []

        def post_side_effect(*args, **kwargs):
            calls.append(kwargs['provider'])
            if kwargs['provider'] == 'groq_gpt_oss':
                raise groq_error(
                    GPT_MODEL, 'groq_gpt_oss', skip=True
                )
            if kwargs['provider'] == 'cloudflare_glm':
                return cloudflare_response('{"provider": "cloudflare"}')
            raise AssertionError('Qwen should have been skipped')

        with (
            patch(
                'app.answer_generation.provider_client.generate_json_gemini',
                side_effect=GeminiError('Gemini API error: 429 RESOURCE_EXHAUSTED'),
            ),
            patch(
                'app.answer_generation.provider_client._post_json',
                side_effect=post_side_effect,
            ),
        ):
            result = generate_json_with_fallback(
                PROMPT, settings, max_tokens=512, temperature=0.2
            )

        self.assertEqual(calls, ['groq_gpt_oss', 'cloudflare_glm'])
        self.assertEqual(result.provider, 'Cloudflare GLM-4.7 Flash')
        self.assertEqual(result.model, CLOUDFLARE_MODEL)

    def test_groq_qwen_429_falls_back_to_cloudflare(self):
        settings = provider_settings()
        calls = []

        def post_side_effect(*args, **kwargs):
            calls.append(kwargs['provider'])
            if kwargs['provider'] == 'groq_gpt_oss':
                raise groq_error(GPT_MODEL, 'groq_gpt_oss')
            if kwargs['provider'] == 'groq_qwen':
                raise groq_error(QWEN_MODEL, 'groq_qwen')
            return cloudflare_response('{"provider": "cloudflare"}')

        with (
            patch(
                'app.answer_generation.provider_client.generate_json_gemini',
                side_effect=GeminiError('Gemini API error: 429 RESOURCE_EXHAUSTED'),
            ),
            patch(
                'app.answer_generation.provider_client._post_json',
                side_effect=post_side_effect,
            ),
        ):
            result = generate_json_with_fallback(
                PROMPT, settings, max_tokens=512, temperature=0.2
            )

        self.assertEqual(
            calls, ['groq_gpt_oss', 'groq_qwen', 'cloudflare_glm']
        )
        self.assertEqual(result.provider, 'Cloudflare GLM-4.7 Flash')

    def test_non_retryable_gemini_error_stops_fallback(self):
        settings = provider_settings()
        with (
            patch(
                'app.answer_generation.provider_client.generate_json_gemini',
                side_effect=GeminiError('Gemini API error: 401 unauthorized'),
            ),
            patch(
                'app.answer_generation.provider_client._post_json'
            ) as post,
        ):
            with self.assertRaises(ProviderError) as context:
                generate_json_with_fallback(
                    PROMPT, settings, max_tokens=512, temperature=0.2
                )

        self.assertFalse(context.exception.retryable)
        post.assert_not_called()

    def test_all_retryable_failures_raise_multi_provider_error(self):
        settings = provider_settings()

        def post_side_effect(*args, **kwargs):
            provider = kwargs['provider']
            raise groq_error(kwargs['model'], provider)

        with (
            patch(
                'app.answer_generation.provider_client.generate_json_gemini',
                side_effect=GeminiError('Gemini API error: 429 RESOURCE_EXHAUSTED'),
            ),
            patch(
                'app.answer_generation.provider_client._post_json',
                side_effect=post_side_effect,
            ),
            patch('app.answer_generation.provider_client.time.sleep'),
        ):
            with self.assertRaises(ProviderError) as context:
                generate_json_with_fallback(
                    PROMPT, settings, max_tokens=512, temperature=0.2
                )

        self.assertEqual(context.exception.provider, 'multi')
        self.assertTrue(context.exception.retryable)

    def test_groq_truncation_retries_with_more_tokens(self):
        settings = provider_settings()
        payloads = []

        def post_side_effect(*args, **kwargs):
            payloads.append(args[1])
            if len(payloads) == 1:
                return {
                    'choices': [
                        {
                            'message': {'content': '{"partial":'},
                            'finish_reason': 'length',
                        }
                    ]
                }
            return groq_response()

        with (
            patch(
                'app.answer_generation.provider_client.generate_json_gemini',
                side_effect=GeminiError('Gemini API error: 429 RESOURCE_EXHAUSTED'),
            ),
            patch(
                'app.answer_generation.provider_client._post_json',
                side_effect=post_side_effect,
            ),
        ):
            result = generate_json_with_fallback(
                PROMPT, settings, max_tokens=512, temperature=0.2
            )

        self.assertEqual(result.provider, 'Groq GPT-OSS 120B')
        self.assertEqual(len(payloads), 2)
        self.assertGreater(
            payloads[1]['max_tokens'], payloads[0]['max_tokens']
        )

    def test_groq_json_mode_400_retries_without_response_format(self):
        settings = provider_settings()
        payloads = []

        def post_side_effect(*args, **kwargs):
            payload = args[1]
            payloads.append(payload)
            if 'response_format' in payload:
                raise ProviderError(
                    'Provider rejected the request (HTTP 400).',
                    provider='groq_gpt_oss',
                    model=GPT_MODEL,
                    status_code=400,
                    retryable=False,
                    detail='response_format is not supported for this model',
                )
            return groq_response()

        with (
            patch(
                'app.answer_generation.provider_client.generate_json_gemini',
                side_effect=GeminiError('Gemini API error: 429 RESOURCE_EXHAUSTED'),
            ),
            patch(
                'app.answer_generation.provider_client._post_json',
                side_effect=post_side_effect,
            ),
        ):
            result = generate_json_with_fallback(
                PROMPT, settings, max_tokens=512, temperature=0.2
            )

        self.assertEqual(result.provider, 'Groq GPT-OSS 120B')
        self.assertIn('response_format', payloads[0])
        self.assertNotIn('response_format', payloads[1])

    def test_friendly_errors_do_not_expose_raw_provider_details(self):
        all_down = ProviderError(
            'All configured AI providers are temporarily unavailable.',
            provider='multi',
            model='',
            retryable=True,
        )
        self.assertIn(
            'temporarily unavailable',
            service._friendly_provider_error(all_down),
        )

        config_error = ProviderError(
            'Provider rejected the credentials.',
            provider='groq_gpt_oss',
            model=GPT_MODEL,
            status_code=401,
            retryable=False,
            detail='raw secret-bearing provider response',
        )
        message = service._friendly_provider_error(config_error)
        self.assertIn('not configured correctly', message)
        self.assertNotIn('raw secret-bearing', message)


if __name__ == '__main__':
    unittest.main()
