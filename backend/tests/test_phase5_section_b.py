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
from app.ingestion.metadata import normalize_subject_name
from app.pyq_analysis.similarity import normalize_question_text
from app.answer_generation.provider_client import ProviderError, ProviderResponse
from app.section_b.schemas import SectionBRequest
from app.section_b.service import (
    SectionBError,
    _generate_unit_questions,
    _prepare_questions,
)
from app.section_b.syllabus_context import extract_units, load_syllabus_context

TEST_ROOT = Path(tempfile.mkdtemp(prefix='examprep-phase5-tests-'))
ENV_KEYS = ('EXAMPREP_DB_PATH', 'EXAMPREP_SECTION_B_PROVIDER')
OLD_ENV: dict[str, str | None] = {}
CLIENTS: list = []

CONTEXT = {
    'branchId': 'IT',
    'year': 'BE',
    'pattern': '2019 Pattern',
    'semester': 'Semester 7',
    'subject': 'Deep Learning',
}

SYLLABUS_TEXT = """Savitribai Phule Pune University
414442: Software Project Management
COURSE CONTENTS
Unit I
Project Management
(06 hrs)
Project planning, scheduling, and risk management.
Textbooks:
1. Software Project Management
414443: Deep Learning
COURSE CONTENTS
Unit I
Fundamentals of Deep Learning
(06 hrs)
What is Deep Learning?, Multilayer Perceptron, Back propagation, Gradient descent,
Vanishing gradient problem, Activation Functions: RELU, LRELU, Optimization Algorithms,
Regularization.
Mapping of Course Outcomes for Unit I
CO1
Unit II
Convolutional Neural Network
(06 hrs)
Introduction to CNN, Convolution Operation, Pooling, AlexNet.
Textbooks:
1. Deep Learning
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def insert_syllabus() -> int:
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO syllabus_documents (
                source_path, relative_path, file_name, file_hash, file_size,
                branch_id, branch_label, academic_year, pattern, semester_scope,
                page_count, text_char_count, subject_count, extraction_status,
                extraction_error, requires_ocr, ingested_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                'source/syllabus.pdf',
                'IT/BE/2019/syllabus.pdf',
                'syllabus.pdf',
                'syllabus-hash',
                1000,
                CONTEXT['branchId'],
                'IT - Information Technology',
                CONTEXT['year'],
                CONTEXT['pattern'],
                'Semester 7',
                1,
                len(SYLLABUS_TEXT),
                2,
                'success',
                '',
                0,
                now(),
                now(),
            ),
        )
        document_id = cursor.lastrowid
        connection.execute(
            """
            INSERT INTO syllabus_document_text (
                syllabus_document_id, content, content_hash
            ) VALUES (?, ?, ?)
            """,
            (document_id, SYLLABUS_TEXT, 'syllabus-content-hash'),
        )
        for name, code in (
            ('Software Project Management', '414442'),
            ('Deep Learning', '414443'),
        ):
            connection.execute(
                """
                INSERT INTO syllabus_subjects (
                    syllabus_document_id, branch_id, branch_label, academic_year,
                    pattern, semester, course_code, subject_name,
                    normalized_subject, source, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    document_id,
                    CONTEXT['branchId'],
                    'IT - Information Technology',
                    CONTEXT['year'],
                    CONTEXT['pattern'],
                    CONTEXT['semester'],
                    code,
                    name,
                    normalize_subject_name(name),
                    'code-text',
                    now(),
                ),
            )
        return document_id


def new_client():
    import main
    from fastapi.testclient import TestClient

    client = TestClient(main.app)
    CLIENTS.append(client)
    return client


def login_client() -> object:
    client = new_client()
    email = f'section-b-{len(CLIENTS)}@example.com'
    signup = client.post(
        '/api/auth/signup',
        json={
            'name': 'Section B User',
            'email': email,
            'password': 'secret123',
            'confirmPassword': 'secret123',
        },
    )
    assert signup.status_code == 201, signup.text
    login = client.post('/api/auth/login', json={'email': email, 'password': 'secret123'})
    assert login.status_code == 200, login.text
    return client


def wait_for_completion(client, timeout: float = 5.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = client.get('/api/section-b/status', params=CONTEXT).json()
        if status['status'] in ('completed', 'failed'):
            return status
        time.sleep(0.05)
    raise AssertionError('Section B generation did not finish in time.')


def setUpModule() -> None:
    global OLD_ENV
    OLD_ENV = {key: os.environ.get(key) for key in ENV_KEYS}
    os.environ['EXAMPREP_DB_PATH'] = str(TEST_ROOT / 'examprep.db')
    os.environ['EXAMPREP_SECTION_B_PROVIDER'] = 'ollama'
    get_settings.cache_clear()
    initialize_database()
    insert_syllabus()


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


class SectionBUnitTests(unittest.TestCase):
    def test_extracts_only_selected_subject_units(self) -> None:
        syllabus = load_syllabus_context(CONTEXT)

        self.assertIsNotNone(syllabus)
        self.assertEqual(syllabus.subject_name, 'Deep Learning')
        self.assertEqual(syllabus.course_code, '414443')
        self.assertEqual([unit.number for unit in syllabus.units], ['I', 'II'])
        self.assertIn('Back propagation', syllabus.units[0].content)
        self.assertNotIn('Project planning', syllabus.units[0].content)

    def test_extracts_stop_at_next_subject_or_books(self) -> None:
        content = """414443: Deep Learning
COURSE CONTENTS
Unit I
Fundamentals of Deep Learning
(06 hrs)
Neural networks and back propagation.
Unit II
Convolutional Neural Network
(06 hrs)
Convolution and pooling.
414444: Machine Learning
COURSE CONTENTS
Unit I
Introduction to Machine Learning
(06 hrs)
Supervised learning.
"""
        units = extract_units(content, 'Deep Learning', '414443')
        self.assertEqual([unit.number for unit in units], ['I', 'II'])

        content_with_books = content.replace(
            '414444: Machine Learning\nCOURSE CONTENTS\nUnit I\nIntroduction to Machine Learning\n(06 hrs)\nSupervised learning.',
            'Books and other resources\n1. Deep Learning',
        )
        units = extract_units(content_with_books, 'Deep Learning', '414443')
        self.assertEqual([unit.number for unit in units], ['I', 'II'])

    def test_prepare_questions_avoids_pyq_copy_and_duplicate(self) -> None:
        settings = get_settings()
        syllabus = load_syllabus_context(CONTEXT)
        groups = [
            {
                'representativeQuestion': 'Explain back propagation with a suitable example.',
                'normalizedQuestion': normalize_question_text(
                    'Explain back propagation with a suitable example.'
                ),
                'marks': 8,
                'frequency': 100.0,
            }
        ]
        raw = json.dumps(
            {
                'questions': [
                    {
                        'unitNumber': 'I',
                        'topicName': 'Back propagation',
                        'question': 'Explain back propagation with a suitable example.',
                        'marks': 8,
                    },
                    {
                        'unitNumber': 'I',
                        'topicName': 'Vanishing gradient problem',
                        'question': 'Discuss the vanishing gradient problem in deep networks.',
                        'marks': 8,
                    },
                    {
                        'unitNumber': 'I',
                        'topicName': 'Vanishing gradient problem',
                        'question': 'Discuss the vanishing gradient problem in deep networks.',
                        'marks': 8,
                    },
                    {
                        'unitNumber': 'II',
                        'topicName': 'Convolution Operation',
                        'question': 'Explain the convolution operation used in CNN with an example.',
                        'marks': 8,
                    },
                ]
            }
        )

        questions = _prepare_questions(raw, syllabus, groups, settings)

        self.assertEqual(len(questions), 2)
        self.assertEqual({question['unitNumber'] for question in questions}, {'I', 'II'})
        self.assertFalse(
            any('back propagation' in question['text'].lower() for question in questions)
        )
        self.assertTrue(all(question['priority'] == 'High' for question in questions))
        self.assertEqual(len({question['groupKey'] for question in questions}), 2)


class SectionBProviderTests(unittest.TestCase):
    @staticmethod
    def _settings(provider: str):
        from types import SimpleNamespace

        return SimpleNamespace(
            section_b_provider=provider,
            gemini_model='gemini-3-flash-preview',
            gemini_max_output_tokens=2048,
            gemini_temperature=0.3,
            ollama_model='qwen3.5:4b',
        )

    def test_gemini_provider_is_used_for_section_b(self) -> None:
        settings = self._settings('gemini')
        with patch(
            'app.section_b.service.generate_json_with_fallback',
            return_value=ProviderResponse(
                '{"questions": []}', 'Gemini Flash', 'gemini-3-flash-preview'
            ),
        ) as fallback:
            text, model = _generate_unit_questions('prompt', settings)

        self.assertEqual(text, '{"questions": []}')
        self.assertEqual(model, 'gemini-3-flash-preview')
        fallback.assert_called_once()

    def test_cloud_failure_becomes_clear_section_b_error(self) -> None:
        settings = self._settings('gemini')
        with patch(
            'app.section_b.service.generate_json_with_fallback',
            side_effect=ProviderError(
                'All providers unavailable',
                provider='multi',
                model='',
                detail='quota exhausted',
            ),
        ):
            with self.assertRaises(SectionBError) as context:
                _generate_unit_questions('prompt', settings)

        self.assertIn('Section B AI provider failed', str(context.exception))
        self.assertIn('quota exhausted', str(context.exception))


class SectionBApiTests(unittest.TestCase):
    def test_generation_requires_authentication(self) -> None:
        client = new_client()
        response = client.post('/api/section-b/generate', json=CONTEXT)
        self.assertEqual(response.status_code, 401)

    def test_missing_model_fails_with_clear_status(self) -> None:
        from app.section_b.ollama_client import OllamaError

        client = login_client()
        with patch(
            'app.section_b.service.ensure_model_available',
            side_effect=OllamaError('Model qwen3.5:4b is not installed in Ollama.'),
        ):
            response = client.post('/api/section-b/generate', json=CONTEXT)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['status'], 'failed')
        self.assertIn('not installed', response.json()['error'])

    def test_generation_status_results_cache_and_idempotency(self) -> None:
        client = login_client()
        prompts: list[str] = []
        def fake_generate(prompt: str, settings) -> str:
            prompts.append(prompt)
            if 'Fundamentals of Deep Learning' in prompt:
                question = {
                    'unitNumber': 'I',
                    'topicName': 'Back propagation',
                    'question': 'Explain back propagation and gradient descent in a neural network.',
                    'marks': 8,
                }
            else:
                question = {
                    'unitNumber': 'II',
                    'topicName': 'Convolution Operation',
                    'question': 'Describe the convolution operation in a CNN with a suitable example.',
                    'marks': 8,
                }
            return json.dumps({'questions': [question]})

        with patch(
            'app.section_b.service.ensure_model_available',
            return_value='qwen3.5:4b',
        ), patch('app.section_b.service.generate_json', side_effect=fake_generate):
            response = client.post('/api/section-b/generate', json=CONTEXT)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertIn(response.json()['status'], ('queued', 'generating', 'completed'))
            status = wait_for_completion(client)

        self.assertEqual(status['status'], 'completed', status)
        self.assertEqual(status['questionCount'], 2)
        self.assertEqual(len(prompts), 2)
        self.assertIn('UNIT I: Fundamentals of Deep Learning', prompts[0])
        self.assertIn('UNIT II: Convolutional Neural Network', prompts[1])
        self.assertTrue(all('Project Management' not in prompt for prompt in prompts))

        results = client.get('/api/section-b/results', params=CONTEXT)
        self.assertEqual(results.status_code, 200, results.text)
        payload = results.json()
        self.assertEqual(payload['summary']['questionCount'], 2)
        self.assertEqual(payload['summary']['model'], 'qwen3.5:4b')
        self.assertEqual(payload['summary']['unitCount'], 2)
        self.assertTrue(
            all(question['source'] == 'Syllabus Based / Non-PYQ' for question in payload['questions'])
        )
        self.assertTrue(all(question['priority'] == 'High' for question in payload['questions']))
        self.assertTrue(all(question['groupKey'] for question in payload['questions']))

        with patch(
            'app.section_b.service.ensure_model_available',
            side_effect=AssertionError('Completed runs must not check the model again.'),
        ), patch(
            'app.section_b.service.generate_json',
            side_effect=AssertionError('Completed runs must not regenerate.'),
        ):
            cached = client.post('/api/section-b/generate', json=SectionBRequest(**CONTEXT).model_dump())
        self.assertEqual(cached.status_code, 200, cached.text)
        self.assertEqual(cached.json()['status'], 'completed')
        self.assertEqual(len(prompts), 2)

        with closing(sqlite3.connect(TEST_ROOT / 'examprep.db')) as connection:
            run_count = connection.execute('SELECT COUNT(*) FROM section_b_runs').fetchone()[0]
            question_count = connection.execute(
                'SELECT COUNT(*) FROM section_b_questions'
            ).fetchone()[0]
        self.assertEqual(run_count, 1)
        self.assertEqual(question_count, 2)


if __name__ == '__main__':
    unittest.main(verbosity=2)
