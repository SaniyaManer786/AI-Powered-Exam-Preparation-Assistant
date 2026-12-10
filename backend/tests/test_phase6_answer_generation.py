import json
import os
import shutil
import sqlite3
import tempfile
import time
import unittest
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from app.config import get_settings
from app.database import get_connection, initialize_database

TEST_ROOT = Path(tempfile.mkdtemp(prefix='examprep-phase6-tests-'))
ENV_KEYS = ('EXAMPREP_DB_PATH', 'EXAMPREP_ANSWER_PROVIDER')
OLD_ENV: dict[str, str | None] = {}
CLIENTS: list = []

CONTEXT = {
    'branchId': 'IT',
    'year': 'BE',
    'pattern': '2019 Pattern',
    'semester': 'Semester 7',
    'subject': 'Deep Learning',
}

ANSWER_JSON = json.dumps(
    {
        'intro': 'Back propagation computes gradients for training a neural network [S1].',
        'sections': [
            {
                'heading': 'Forward and backward pass',
                'points': [
                    'The forward pass computes the network output and loss [S1].',
                    'The backward pass applies the chain rule to obtain gradients [S1].',
                ],
            },
            {
                'heading': 'Role in learning',
                'points': ['An optimiser such as gradient descent updates the weights [S1].'],
            },
            {
                'heading': 'Example',
                'points': [
                    'For a simple XOR network, back propagation updates each weight after '
                    'comparing the predicted output with the target output [S1].'
                ],
            },
        ],
        'diagram': {
            'type': 'mermaid',
            'title': 'Back propagation flow',
            'code': 'flowchart TD\n  A[Input] --> B[Forward pass]\n  B --> C[Loss]\n  C --> D[Backward pass]',
        },
        'usedSourceIds': ['S1'],
        'insufficientContext': False,
    }
)

EDITED_ANSWER = {
    'intro': 'This is the saved edited introduction.',
    'sections': [
        {
            'heading': 'Edited section',
            'points': ['First edited point.', 'Second edited point.'],
        }
    ],
    'diagram': {
        'type': 'mermaid',
        'title': 'Edited diagram',
        'code': 'flowchart LR\n  A --> B',
    },
    'insufficientContext': False,
}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def login_client() -> tuple[object, int]:
    import main
    from fastapi.testclient import TestClient

    client = TestClient(main.app)
    CLIENTS.append(client)
    email = f'phase6-{len(CLIENTS)}@example.com'
    signup = client.post(
        '/api/auth/signup',
        json={
            'name': 'Phase Six User',
            'email': email,
            'password': 'secret123',
            'confirmPassword': 'secret123',
        },
    )
    assert signup.status_code == 201, signup.text
    login = client.post('/api/auth/login', json={'email': email, 'password': 'secret123'})
    assert login.status_code == 200, login.text
    return client, login.json()['user']['id']


def insert_question_sources(user_id: int) -> tuple[int, int]:
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO pyq_analysis_runs (
                user_id, branch_id, academic_year, pattern, semester, subject,
                candidate_papers, eligible_papers, successfully_analysed,
                partially_analysed, failed_papers, ocr_required_papers,
                total_questions, group_count, similarity_threshold,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 1, 1, 1, 0, 0, 0, 1, 1, 0.55, ?, ?)
            """,
            (
                user_id,
                CONTEXT['branchId'],
                CONTEXT['year'],
                CONTEXT['pattern'],
                CONTEXT['semester'],
                CONTEXT['subject'],
                now(),
                now(),
            ),
        )
        analysis_run_id = cursor.lastrowid
        cursor = connection.execute(
            """
            INSERT INTO pyq_documents (
                source_path, relative_path, file_name, file_hash, file_size,
                branch_id, branch_label, academic_year, pattern, subject,
                normalized_subject, paper_label, page_count, text_char_count,
                extraction_status, extraction_error, requires_ocr, ingested_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f'source/Paper_{user_id}.pdf',
                f'Deep Learning/Paper_{user_id}.pdf',
                f'Paper_{user_id}.pdf',
                'paper-hash',
                1000,
                CONTEXT['branchId'],
                'IT - Information Technology',
                CONTEXT['year'],
                CONTEXT['pattern'],
                CONTEXT['subject'],
                'deep learning',
                '2025',
                1,
                100,
                'success',
                '',
                0,
                now(),
                now(),
            ),
        )
        document_id = cursor.lastrowid
        cursor = connection.execute(
            """
            INSERT INTO pyq_questions (
                document_id, question_key, branch_id, academic_year, pattern,
                subject, question_number, marks, original_text, normalized_text,
                page_number, uncertain, warning, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                document_id,
                f'phase6-question-{user_id}',
                CONTEXT['branchId'],
                CONTEXT['year'],
                CONTEXT['pattern'],
                CONTEXT['subject'],
                '1',
                8,
                'Explain back propagation with a labelled diagram.',
                'explain back propagation with a labelled diagram',
                1,
                0,
                '',
                now(),
            ),
        )
        question_id = cursor.lastrowid
        cursor = connection.execute(
            """
            INSERT INTO pyq_question_groups (
                run_id, representative_question_id, normalized_text, frequency,
                paper_count, priority, marks, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                analysis_run_id,
                question_id,
                'explain back propagation with a labelled diagram',
                100.0,
                1,
                'High',
                8,
                now(),
            ),
        )
        group_id = cursor.lastrowid
        connection.execute(
            'INSERT INTO pyq_question_group_links (group_id, question_id) VALUES (?, ?)',
            (group_id, question_id),
        )

        cursor = connection.execute(
            """
            INSERT INTO section_b_runs (
                user_id, branch_id, academic_year, pattern, semester, subject,
                status, stage, model, unit_count, question_count, error,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'completed', 'Completed', 'qwen3.5:4b', 1, 1, '', ?, ?)
            """,
            (
                user_id,
                CONTEXT['branchId'],
                CONTEXT['year'],
                CONTEXT['pattern'],
                CONTEXT['semester'],
                CONTEXT['subject'],
                now(),
                now(),
            ),
        )
        section_b_run_id = cursor.lastrowid
        cursor = connection.execute(
            """
            INSERT INTO section_b_questions (
                run_id, unit_number, topic_name, question_text, normalized_text,
                marks, priority, source, model, group_key, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                section_b_run_id,
                'I',
                'Gradient descent',
                'Describe gradient descent and explain its role in training.',
                'describe gradient descent and explain its role in training',
                5,
                'High',
                'Syllabus Based / Non-PYQ',
                'qwen3.5:4b',
                'B1',
                now(),
            ),
        )
        section_b_question_id = cursor.lastrowid
    return group_id, section_b_question_id


def retrieval_result(asset_file: Path | None = None) -> dict:
    images = []
    if asset_file is not None:
        images.append(
            {
                'asset_path': str(asset_file),
                'page_number': 220,
                'width': 640,
                'height': 480,
                'nearby_text': 'Figure 6.5 back propagation',
            }
        )
    return {
        'status': 'ok',
        'count': 1,
        'results': [
            {
                'chunk_id': 'chunk-1',
                'source_type': 'book',
                'source_filename': 'Deep Learning Book 1.pdf',
                'source_path': 'RAG/Knowledge_Base/IT/BE/Sem-7/Deep Learning/Books/Deep Learning Book 1.pdf',
                'topic': 'Deep Learning',
                'page_number': 220,
                'chunk_text': 'Back propagation computes gradients using the chain rule.',
                'similarity': 0.82,
                'image_assets': images,
                'rank': 1,
            }
        ],
    }


def wait_for_status(client, expected: tuple[str, ...], timeout: float = 5.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = client.get('/api/answer-generation/status', params=CONTEXT).json()
        if status['status'] in expected:
            return status
        time.sleep(0.05)
    raise AssertionError('Answer generation did not finish in time.')


def wait_for_items(client, timeout: float = 5.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        result = client.get('/api/answer-generation/results', params=CONTEXT).json()
        if all(item['status'] not in ('queued', 'generating') for item in result['answers']):
            return result
        time.sleep(0.05)
    raise AssertionError('Answer items did not finish in time.')


def setUpModule() -> None:
    global OLD_ENV
    OLD_ENV = {key: os.environ.get(key) for key in ENV_KEYS}
    os.environ['EXAMPREP_DB_PATH'] = str(TEST_ROOT / 'examprep.db')
    os.environ['EXAMPREP_ANSWER_PROVIDER'] = 'ollama'
    get_settings.cache_clear()
    initialize_database()


def tearDownModule() -> None:
    for client in CLIENTS:
        client.close()
    CLIENTS.clear()
    for key, value in OLD_ENV.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value
    get_settings.cache_clear()
    shutil.rmtree(TEST_ROOT, ignore_errors=True)


class AnswerGenerationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client, self.user_id = login_client()
        self.group_id, self.section_b_question_id = insert_question_sources(self.user_id)
        self.asset_dir = TEST_ROOT / 'assets'
        self.asset_dir.mkdir(exist_ok=True)
        self.asset_file = self.asset_dir / 'figure.jpeg'
        self.asset_file.write_bytes(b'fake-jpeg')

    def test_questions_endpoint_and_scope_validation(self) -> None:
        import main
        from fastapi.testclient import TestClient

        anonymous = TestClient(main.app)
        CLIENTS.append(anonymous)
        unauthorized = anonymous.get('/api/answer-generation/questions', params=CONTEXT)
        self.assertEqual(unauthorized.status_code, 401)

        response = self.client.get('/api/answer-generation/questions', params=CONTEXT)
        self.assertEqual(response.status_code, 200, response.text)
        ids = {question['id'] for question in response.json()['questions']}
        self.assertEqual(ids, {f'A-{self.group_id}', f'B-{self.section_b_question_id}'})

        unsupported = self.client.get(
            '/api/answer-generation/questions',
            params={**CONTEXT, 'subject': 'Machine Learning'},
        )
        self.assertEqual(unsupported.status_code, 422)
        self.assertIn('Deep Learning only', unsupported.json()['detail'])

    def test_selection_check_only_returns_requested_questions(self) -> None:
        from app.answer_generation.service import _selected_questions

        with get_connection() as connection:
            base_group = connection.execute(
                'SELECT run_id, representative_question_id FROM pyq_question_groups WHERE id = ?',
                (self.group_id,),
            ).fetchone()
            base_section_b = connection.execute(
                'SELECT run_id FROM section_b_questions WHERE id = ?',
                (self.section_b_question_id,),
            ).fetchone()
            extra_a = connection.execute(
                """
                INSERT INTO pyq_question_groups (
                    run_id, representative_question_id, normalized_text, frequency,
                    paper_count, priority, marks, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    base_group['run_id'],
                    base_group['representative_question_id'],
                    'explain activation functions',
                    75.0,
                    1,
                    'Medium',
                    7,
                    now(),
                ),
            ).lastrowid
            extra_b = connection.execute(
                """
                INSERT INTO section_b_questions (
                    run_id, unit_number, topic_name, question_text, normalized_text,
                    marks, priority, source, model, group_key, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    base_section_b['run_id'],
                    'II',
                    'Activation functions',
                    'Explain sigmoid and ReLU activation functions.',
                    'explain sigmoid and relu activation functions',
                    5,
                    'Medium',
                    'Syllabus Based / Non-PYQ',
                    'qwen3.5:4b',
                    'B2',
                    now(),
                ),
            ).lastrowid

        a1 = f'A-{self.group_id}'
        a2 = f'A-{extra_a}'
        b1 = f'B-{self.section_b_question_id}'
        b2 = f'B-{extra_b}'
        cases = {
            'single': [a1],
            'multiple-section-a': [a1, a2],
            'section-b': [b1, b2],
            'both-sections': [a1, a2, b1, b2],
        }
        for label, selected in cases.items():
            resolved = _selected_questions(CONTEXT, self.user_id, selected)
            self.assertEqual([question['id'] for question in resolved], selected, label)
            self.assertEqual(
                [question['section'] for question in resolved],
                ['A' if question_id.startswith('A-') else 'B' for question_id in selected],
                label,
            )
            self.assertTrue(all(question['text'] for question in resolved), label)
            self.assertTrue(all(question['effectiveMarks'] > 0 for question in resolved), label)

        saved = self.client.put(
            '/api/question-selection',
            json={**CONTEXT, 'questionIds': cases['both-sections']},
        )
        self.assertEqual(saved.status_code, 200, saved.text)
        resolved = _selected_questions(CONTEXT, self.user_id, cases['both-sections'])
        self.assertEqual(
            [question['id'] for question in resolved], cases['both-sections']
        )

    def test_question_selection_persists_deduplicates_and_is_user_isolated(self) -> None:
        selected = [
            f'A-{self.group_id}',
            f'B-{self.section_b_question_id}',
            f'A-{self.group_id}'.lower(),
        ]
        saved = self.client.put(
            '/api/question-selection',
            json={**CONTEXT, 'questionIds': selected},
        )
        self.assertEqual(saved.status_code, 200, saved.text)
        payload = saved.json()
        self.assertEqual(
            payload['questionIds'],
            [f'A-{self.group_id}', f'B-{self.section_b_question_id}'],
        )
        self.assertEqual(len(payload['questions']), 2)
        by_id = {question['id']: question for question in payload['questions']}
        self.assertEqual(by_id[f'A-{self.group_id}']['section'], 'A')
        self.assertEqual(by_id[f'B-{self.section_b_question_id}']['section'], 'B')
        self.assertEqual(by_id[f'A-{self.group_id}']['marks'], 8)
        self.assertEqual(by_id[f'B-{self.section_b_question_id}']['marks'], 5)

        reloaded = self.client.get('/api/question-selection', params=CONTEXT)
        self.assertEqual(reloaded.status_code, 200, reloaded.text)
        self.assertEqual(reloaded.json()['questionIds'], payload['questionIds'])

        again = self.client.put(
            '/api/question-selection',
            json={
                **CONTEXT,
                'questionIds': [f'A-{self.group_id}', f'A-{self.group_id}'],
            },
        )
        self.assertEqual(again.status_code, 200, again.text)
        self.assertEqual(again.json()['questionIds'], [f'A-{self.group_id}'])

        with closing(sqlite3.connect(TEST_ROOT / 'examprep.db')) as connection:
            count = connection.execute(
                'SELECT COUNT(*) FROM question_selections WHERE user_id = ?',
                (self.user_id,),
            ).fetchone()[0]
        self.assertEqual(count, 1)

        other_client, _ = login_client()
        other = other_client.get('/api/question-selection', params=CONTEXT)
        self.assertEqual(other.status_code, 200, other.text)
        self.assertEqual(other.json()['questionIds'], [])

    def test_generation_uses_saved_marks_context_sources_and_is_idempotent(self) -> None:
        prompts = []

        def fake_generate(prompt, settings, options=None, require_complete=False):
            prompts.append(prompt)
            return ANSWER_JSON

        selected = [f'A-{self.group_id}', f'B-{self.section_b_question_id}']
        with patch(
            'app.answer_generation.service.ensure_model_available',
            return_value='qwen3.5:4b',
        ), patch(
            'app.answer_generation.service.retrieve',
            return_value=retrieval_result(self.asset_file),
        ), patch(
            'app.answer_generation.service.RAG_ASSETS_ROOT',
            self.asset_dir,
        ), patch(
            'app.answer_generation.service.generate_json',
            side_effect=fake_generate,
        ):
            response = self.client.post(
                '/api/answer-generation/generate',
                json={**CONTEXT, 'questionIds': selected},
            )
            self.assertEqual(response.status_code, 200, response.text)
            status = wait_for_status(self.client, ('completed', 'failed'))

        self.assertEqual(status['status'], 'completed', status)
        self.assertEqual(status['selectedCount'], 2)
        self.assertEqual(status['completedCount'], 2)
        self.assertEqual(len(prompts), 2)
        self.assertIn('Question marks: 8', '\n'.join(prompts))
        self.assertIn('Question marks: 5', '\n'.join(prompts))

        result = self.client.get('/api/answer-generation/results', params=CONTEXT)
        self.assertEqual(result.status_code, 200, result.text)
        payload = result.json()
        by_question = {item['questionId']: item for item in payload['answers']}
        self.assertEqual(by_question[f'A-{self.group_id}']['marks'], 8)
        self.assertEqual(by_question[f'B-{self.section_b_question_id}']['marks'], 5)
        answer = by_question[f'A-{self.group_id}']['answer']
        self.assertIn('Back propagation', answer['intro'])
        self.assertEqual(answer['sections'][-1]['heading'], 'Example')
        self.assertFalse(answer['insufficientContext'])
        self.assertEqual(answer['diagram']['type'], 'mermaid')
        source = by_question[f'A-{self.group_id}']['sources'][0]
        self.assertTrue(source['used'])
        self.assertEqual(source['sourceFilename'], 'Deep Learning Book 1.pdf')
        self.assertEqual(source['pageNumber'], 220)
        self.assertEqual(len(source['imageAssets']), 1)

        self.assertEqual(len(prompts), 2)
        with patch(
            'app.answer_generation.service.ensure_model_available',
            side_effect=AssertionError('Completed selection must not be regenerated.'),
        ), patch(
            'app.answer_generation.service.generate_json',
            side_effect=AssertionError('Completed selection must not be regenerated.'),
        ):
            cached = self.client.post(
                '/api/answer-generation/generate',
                json={**CONTEXT, 'questionIds': selected},
            )
        self.assertEqual(cached.status_code, 200, cached.text)
        self.assertEqual(cached.json()['status'], 'completed')
        self.assertEqual(len(prompts), 2)

        unknown = self.client.post(
            '/api/answer-generation/generate',
            json={**CONTEXT, 'questionIds': ['A-999999']},
        )
        self.assertEqual(unknown.status_code, 422)
        self.assertIn('not available', unknown.json()['detail'])

    def test_edit_regenerate_failure_retry_and_user_isolation(self) -> None:
        selected = [f'A-{self.group_id}']
        with patch(
            'app.answer_generation.service.ensure_model_available',
            return_value='qwen3.5:4b',
        ), patch(
            'app.answer_generation.service.retrieve',
            return_value=retrieval_result(),
        ), patch(
            'app.answer_generation.service.generate_json',
            return_value=ANSWER_JSON,
        ):
            response = self.client.post(
                '/api/answer-generation/generate',
                json={**CONTEXT, 'questionIds': selected},
            )
            self.assertEqual(response.status_code, 200, response.text)
            wait_for_status(self.client, ('completed', 'failed'))

        item_id = self.client.get(
            '/api/answer-generation/results', params=CONTEXT
        ).json()['answers'][0]['id']
        edited = self.client.patch(
            f'/api/answer-generation/items/{item_id}',
            json={'answer': EDITED_ANSWER},
        )
        self.assertEqual(edited.status_code, 200, edited.text)
        self.assertTrue(edited.json()['edited'])
        self.assertEqual(
            edited.json()['answer']['intro'], 'This is the saved edited introduction.'
        )

        with patch(
            'app.answer_generation.service.ensure_model_available',
            return_value='qwen3.5:4b',
        ), patch(
            'app.answer_generation.service.retrieve',
            return_value={'status': 'no_results', 'results': []},
        ):
            failed = self.client.post(f'/api/answer-generation/items/{item_id}/regenerate')
            self.assertEqual(failed.status_code, 200, failed.text)
            failed_result = wait_for_items(self.client)
        failed_item = next(item for item in failed_result['answers'] if item['id'] == item_id)
        self.assertEqual(failed_item['status'], 'failed')
        self.assertIn('source context', failed_item['error'])
        self.assertEqual(
            failed_item['answer']['intro'], 'This is the saved edited introduction.'
        )

        with patch(
            'app.answer_generation.service.ensure_model_available',
            return_value='qwen3.5:4b',
        ), patch(
            'app.answer_generation.service.retrieve',
            return_value=retrieval_result(),
        ), patch(
            'app.answer_generation.service.generate_json',
            return_value=ANSWER_JSON,
        ):
            retried = self.client.post(f'/api/answer-generation/items/{item_id}/regenerate')
            self.assertEqual(retried.status_code, 200, retried.text)
            retried_result = wait_for_items(self.client)
        retried_item = next(item for item in retried_result['answers'] if item['id'] == item_id)
        self.assertEqual(retried_item['status'], 'completed')
        self.assertFalse(retried_item['edited'])

        other_client, _ = login_client()
        forbidden = other_client.patch(
            f'/api/answer-generation/items/{item_id}',
            json={'answer': EDITED_ANSWER},
        )
        self.assertEqual(forbidden.status_code, 422)
        forbidden_regen = other_client.post(
            f'/api/answer-generation/items/{item_id}/regenerate'
        )
        self.assertEqual(forbidden_regen.status_code, 422)

        with closing(sqlite3.connect(TEST_ROOT / 'examprep.db')) as connection:
            run_count = connection.execute(
                'SELECT COUNT(*) FROM answer_generation_runs WHERE user_id = ?',
                (self.user_id,),
            ).fetchone()[0]
            item_count = connection.execute(
                'SELECT COUNT(*) FROM answer_generation_items WHERE id = ?',
                (item_id,),
            ).fetchone()[0]
        self.assertEqual(run_count, 1)
        self.assertEqual(item_count, 1)

    def test_reference_asset_requires_owner_and_returns_file(self) -> None:
        selected = [f'A-{self.group_id}']
        with patch(
            'app.answer_generation.service.ensure_model_available',
            return_value='qwen3.5:4b',
        ), patch(
            'app.answer_generation.service.retrieve',
            return_value=retrieval_result(self.asset_file),
        ), patch(
            'app.answer_generation.service.RAG_ASSETS_ROOT',
            self.asset_dir,
        ), patch(
            'app.answer_generation.service.generate_json',
            return_value=ANSWER_JSON,
        ):
            self.client.post(
                '/api/answer-generation/generate',
                json={**CONTEXT, 'questionIds': selected},
            )
            wait_for_status(self.client, ('completed', 'failed'))

        item_id = self.client.get(
            '/api/answer-generation/results', params=CONTEXT
        ).json()['answers'][0]['id']
        with patch(
            'app.answer_generation.service.RAG_ASSETS_ROOT',
            self.asset_dir,
        ):
            asset = self.client.get(f'/api/answer-generation/items/{item_id}/assets/0')
            self.assertEqual(asset.status_code, 200)
            self.assertEqual(asset.content, b'fake-jpeg')

            other_client, _ = login_client()
            forbidden = other_client.get(
                f'/api/answer-generation/items/{item_id}/assets/0'
            )
            self.assertEqual(forbidden.status_code, 404)


class GeminiTruncationRegressionTests(unittest.TestCase):
    """Guard the fix for HTTP 200 responses whose JSON is cut off by MAX_TOKENS."""

    @staticmethod
    def _settings(max_output_tokens: int):
        from types import SimpleNamespace

        return SimpleNamespace(
            gemini_api_key='test-key',
            gemini_timeout_seconds=60,
            gemini_temperature=0.3,
            gemini_max_output_tokens=max_output_tokens,
            gemini_model='gemini-3-flash-preview',
        )

    @staticmethod
    def _valid_answer_text() -> str:
        return json.dumps(
            {
                'intro': 'Recursive Neural Network definition [S1].',
                'sections': [{'heading': 'Types', 'points': ['Type one [S1].']}],
                'diagram': None,
                'usedSourceIds': ['S1'],
                'insufficientContext': False,
            }
        )

    @staticmethod
    def _response(finish_reason, text):
        class _Part:
            def __init__(self, value):
                self.text = value

        class _Content:
            def __init__(self, value):
                self.parts = [_Part(value)]

        class _Candidate:
            def __init__(self, reason, value):
                self.finish_reason = reason
                self.content = _Content(value)

        class _Response:
            def __init__(self, reason, value):
                self.candidates = [_Candidate(reason, value)]
                self.text = value

        return _Response(finish_reason, text)

    def _make_client(self, responses, calls):
        from google.genai import types

        class _Models:
            def generate_content(self, model, contents, config):
                calls.append(config.max_output_tokens)
                if not responses:
                    return GeminiTruncationRegressionTests._response(
                        types.FinishReason.MAX_TOKENS, '{"intro": "partial'
                    )
                return responses.pop(0)

        class _Client:
            def __init__(self, *args, **kwargs):
                self.models = _Models()

        return _Client

    def test_truncated_json_retries_with_larger_output_budget(self) -> None:
        import google.genai as genai_module
        from google.genai import types
        from app.answer_generation.gemini_client import generate_json_gemini

        valid = self._valid_answer_text()
        calls: list[int] = []
        responses = [
            self._response(types.FinishReason.MAX_TOKENS, '{"intro": "partial'),
            self._response(types.FinishReason.STOP, valid),
        ]
        with patch.object(genai_module, 'Client', self._make_client(responses, calls)):
            result = generate_json_gemini('prompt', self._settings(2048))

        self.assertEqual(json.loads(result)['intro'], 'Recursive Neural Network definition [S1].')
        self.assertEqual(calls[0], 2048)
        self.assertGreater(calls[1], calls[0])

    def test_persistent_truncation_raises_clear_error(self) -> None:
        import google.genai as genai_module
        from app.answer_generation.gemini_client import GeminiError, generate_json_gemini

        calls: list[int] = []
        with patch.object(genai_module, 'Client', self._make_client([], calls)):
            with self.assertRaises(GeminiError) as raised:
                generate_json_gemini('prompt', self._settings(2048))
        self.assertIn('truncated', str(raised.exception).lower())
        self.assertEqual(len(calls), 3)
        self.assertEqual(calls, sorted(calls))

    def test_row_to_item_exposes_stored_effective_marks(self) -> None:
        from app.answer_generation.service import _row_to_item

        row = {
            'id': 30,
            'question_key': 'A-8420',
            'section': 'A',
            'source_question_id': 8420,
            'question_text': 'Describe Recursive Neural Network and types of Recursive Neural Network. Explain its advantages. [9]',
            'marks': 9,
            'original_marks': 9,
            'effective_marks': 9,
            'marks_source': 'actual',
            'status': 'failed',
            'answer_json': '',
            'sources_json': '[]',
            'edited': 0,
            'error': 'The model did not return valid JSON for the answer.',
            'model': '',
            'completed_at': None,
            'updated_at': now(),
        }
        item = _row_to_item(row)
        self.assertEqual(item['marks'], 9)
        self.assertEqual(item['effectiveMarks'], 9)
        self.assertEqual(item['originalMarks'], 9)
        self.assertEqual(item['marksSource'], 'actual')
        self.assertFalse(item['isDefaultMarks'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
