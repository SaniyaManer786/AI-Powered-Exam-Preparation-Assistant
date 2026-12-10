import os
import shutil
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from app.config import get_settings
from app.database import initialize_database, get_connection
from app.pyq_analysis.extractor import extract_questions
from app.pyq_analysis.priority import classify_priority
from app.pyq_analysis.similarity import normalize_question_text, similarity_score

TEST_ROOT = Path(tempfile.mkdtemp(prefix='examprep-phase4-tests-'))
ENV_KEYS = ('EXAMPREP_DB_PATH', 'EXAMPREP_SIMILARITY_THRESHOLD')
OLD_ENV: dict[str, str | None] = {}
CLIENTS: list = []

CONTEXT = {
    'branchId': 'COMP',
    'year': 'TE',
    'pattern': '2019 Pattern',
    'semester': 'Semester 5',
    'subject': 'Deep Learning',
}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def insert_document(
    *,
    relative_path: str,
    file_hash: str,
    content: str,
    extraction_status: str = 'success',
    requires_ocr: int = 0,
    paper_label: str = '2024',
    subject: str = CONTEXT['subject'],
) -> int:
    with get_connection() as connection:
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
                f'source/{relative_path}',
                relative_path,
                Path(relative_path).name,
                file_hash,
                1000,
                CONTEXT['branchId'],
                'COMP - Computer Engineering',
                CONTEXT['year'],
                CONTEXT['pattern'],
                subject,
                subject.lower(),
                paper_label,
                1,
                len(content),
                extraction_status,
                '',
                requires_ocr,
                now(),
                now(),
            ),
        )
        document_id = cursor.lastrowid
        if content:
            connection.execute(
                'INSERT INTO pyq_document_text (pyq_document_id, content, content_hash) VALUES (?, ?, ?)',
                (document_id, content, f'hash-{document_id}'),
            )
        return document_id


class Phase4ExtractionTests(unittest.TestCase):
    def test_extracts_question_labels_marks_pages_and_avoids_subpart_letter(self) -> None:
        content = """--- Page 1 ---
Q1 Explain Hadoop architecture in detail. [8]
Q1(a) Describe Hadoop architecture with a neat diagram. [8]
Q1(b) Compare Hadoop and Spark with examples. [5]
All questions are compulsory.
Q2 State the phases of the software project management life cycle. [3]
--- Page 2 ---
Q3 Describe indexing and relevance feedback in information retrieval. [5]
"""
        questions = extract_questions(content)

        self.assertEqual([q.question_number for q in questions], ['1', '1(a)', '1(b)', '2', '3'])
        self.assertEqual([q.marks for q in questions], [8, 8, 5, 3, 5])
        self.assertEqual([q.page_number for q in questions], [1, 1, 1, 1, 2])
        self.assertTrue(questions[4].original_text.startswith('Describe indexing'))
        self.assertNotIn('All questions are compulsory', questions[2].original_text)
        self.assertFalse(any(q.uncertain for q in questions))

    def test_filters_instruction_boilerplate_and_address_artifacts(self) -> None:
        content = """--- Page 1 ---
Total No. of Questions : 4]
[Total No. of Pages : 2
Instructions to the candidates:
1) Answer Q.1 or Q.2
2) Assume suitable data, if necessary.
3) Neat diagrams must be drawn wherever necessary.
4) Figures to the right indicate full marks.
Q1) a) Draw and explain an artificial neuron. [5]
b) Explain mini-batch gradient descent with an example. [5]
49.248.216.237 static-237
"""
        questions = extract_questions(content)

        self.assertEqual([q.question_number for q in questions], ['1(a)', '1(b)'])
        self.assertEqual([q.marks for q in questions], [5, 5])
        self.assertFalse(any('diagrams must be drawn' in q.original_text for q in questions))
        self.assertFalse(any('static-237' in q.original_text for q in questions))

    def test_similarity_groups_paraphrases_and_separates_unrelated(self) -> None:
        first = normalize_question_text('Explain Hadoop architecture with HDFS and MapReduce.')
        second = normalize_question_text('Describe Hadoop architecture using HDFS and MapReduce.')
        unrelated = normalize_question_text('State the phases of the software project management life cycle.')

        self.assertGreaterEqual(similarity_score(first, second), 0.55)
        self.assertLess(similarity_score(first, unrelated), 0.55)

    def test_priority_thresholds_cover_all_categories_and_boundaries(self) -> None:
        self.assertEqual(classify_priority(4 / 13 * 100), 'High')
        self.assertEqual(classify_priority(3 / 13 * 100), 'High')
        self.assertEqual(classify_priority(2 / 13 * 100), 'Medium')
        self.assertEqual(classify_priority(1 / 13 * 100), 'Low')
        self.assertEqual(classify_priority(20), 'High')
        self.assertEqual(classify_priority(19.99), 'Medium')
        self.assertEqual(classify_priority(10), 'Medium')
        self.assertEqual(classify_priority(9.99), 'Low')
        self.assertEqual(classify_priority(0), 'Not Found')


class Phase4ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        global OLD_ENV
        OLD_ENV = {key: os.environ.get(key) for key in ENV_KEYS}
        os.environ['EXAMPREP_DB_PATH'] = str(TEST_ROOT / 'examprep.db')
        os.environ.pop('EXAMPREP_SIMILARITY_THRESHOLD', None)
        get_settings.cache_clear()
        initialize_database()

        insert_document(
            relative_path='Deep Learning/Paper_01.pdf',
            file_hash='hash-1',
            content='Q1 Explain Hadoop architecture with HDFS and MapReduce. [8]\n'
                    'Q2 Describe indexing and relevance feedback. [5]',
        )
        insert_document(
            relative_path='Deep Learning/Paper_02.pdf',
            file_hash='hash-2',
            content='Q1 Describe Hadoop architecture using HDFS and MapReduce. [8]\n'
                    'Q2 State the phases of the software project management life cycle. [3]',
        )
        insert_document(
            relative_path='Deep Learning/Failed_Scanned.pdf',
            file_hash='hash-3',
            content='',
            extraction_status='failed',
            requires_ocr=1,
        )
        insert_document(
            relative_path='Deep Learning/Duplicate_Paper_01.pdf',
            file_hash='hash-1',
            content='Q1 Explain Hadoop architecture with HDFS and MapReduce. [8]\n'
                    'Q2 Describe indexing and relevance feedback. [5]',
        )

    @classmethod
    def tearDownClass(cls) -> None:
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

    def client_with_user(self):
        client, _ = self.client_with_user_id()
        return client

    def client_with_user_id(self):
        import main
        from fastapi.testclient import TestClient

        client = TestClient(main.app)
        CLIENTS.append(client)
        email = f'phase4-{len(CLIENTS)}@example.com'
        signup = client.post(
            '/api/auth/signup',
            json={
                'name': 'Phase Four User',
                'email': email,
                'password': 'secret123',
                'confirmPassword': 'secret123',
            },
        )
        self.assertEqual(signup.status_code, 201, signup.text)
        login = client.post(
            '/api/auth/login', json={'email': email, 'password': 'secret123'}
        )
        self.assertEqual(login.status_code, 200, login.text)
        return client, signup.json()['user']['id']

    def test_authenticated_analysis_groups_frequencies_and_is_idempotent(self) -> None:
        import main
        from fastapi.testclient import TestClient

        anonymous = TestClient(main.app)
        CLIENTS.append(anonymous)
        unauthorized = anonymous.post('/api/pyq-analysis/run', json=CONTEXT)
        self.assertEqual(unauthorized.status_code, 401)

        client = self.client_with_user()
        response = client.post('/api/pyq-analysis/run', json=CONTEXT)
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()

        self.assertEqual(result['summary']['candidatePapers'], 3)
        self.assertEqual(result['summary']['eligiblePapers'], 2)
        self.assertEqual(result['summary']['successfullyAnalysed'], 2)
        self.assertEqual(result['summary']['failedPapers'], 1)
        self.assertEqual(result['summary']['ocrRequiredPapers'], 1)
        self.assertEqual(result['summary']['totalQuestions'], 4)
        self.assertEqual(result['summary']['groupCount'], 3)

        groups = result['groups']
        self.assertEqual(groups[0]['frequency'], 100.0)
        self.assertEqual(groups[0]['priority'], 'High')
        self.assertEqual(groups[0]['paperCount'], 2)
        self.assertEqual(len(groups[0]['sources']), 2)
        self.assertIn('Hadoop architecture', groups[0]['representativeQuestion'])

        high_groups = [group for group in groups if group['priority'] == 'High']
        self.assertEqual(len(high_groups), 3)
        self.assertTrue(all(group['frequency'] in (50.0, 100.0) for group in high_groups))

        results = client.get('/api/pyq-analysis/results', params=CONTEXT)
        self.assertEqual(results.status_code, 200, results.text)
        self.assertEqual(results.json()['summary']['groupCount'], 3)

        status = client.get('/api/pyq-analysis/status', params=CONTEXT)
        self.assertEqual(status.status_code, 200, status.text)
        self.assertEqual(status.json()['status'], 'completed')

        second = client.post('/api/pyq-analysis/run', json=CONTEXT)
        self.assertEqual(second.status_code, 200, second.text)
        self.assertEqual(second.json()['summary']['groupCount'], 3)

        with closing(sqlite3.connect(TEST_ROOT / 'examprep.db')) as connection:
            question_count = connection.execute('SELECT COUNT(*) FROM pyq_questions').fetchone()[0]
            run_count = connection.execute('SELECT COUNT(*) FROM pyq_analysis_runs').fetchone()[0]
            link_count = connection.execute(
                'SELECT COUNT(*) FROM pyq_question_group_links'
            ).fetchone()[0]
        self.assertEqual(question_count, 4)
        self.assertEqual(run_count, 1)
        self.assertEqual(link_count, 4)

    def test_concurrent_identical_requests_create_single_updated_run(self) -> None:
        from app.pyq_analysis.service import analyse_subject

        _, user_id = self.client_with_user_id()

        def run_analysis(_index: int) -> dict:
            return analyse_subject(CONTEXT, user_id)

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(run_analysis, range(2)))

        for result in results:
            self.assertEqual(result['summary']['groupCount'], 3)
            self.assertEqual(result['summary']['totalQuestions'], 4)

        with closing(sqlite3.connect(TEST_ROOT / 'examprep.db')) as connection:
            runs = connection.execute(
                """
                SELECT id, total_questions, group_count
                FROM pyq_analysis_runs
                WHERE user_id = ? AND branch_id = ? AND academic_year = ?
                  AND pattern = ? AND semester = ? AND subject = ?
                """,
                (
                    user_id,
                    CONTEXT['branchId'],
                    CONTEXT['year'],
                    CONTEXT['pattern'],
                    CONTEXT['semester'],
                    CONTEXT['subject'],
                ),
            ).fetchall()
            self.assertEqual(len(runs), 1)
            self.assertEqual(runs[0][1], 4)
            self.assertEqual(runs[0][2], 3)
            group_count = connection.execute(
                'SELECT COUNT(*) FROM pyq_question_groups WHERE run_id = ?',
                (runs[0][0],),
            ).fetchone()[0]
            link_count = connection.execute(
                """
                SELECT COUNT(*) FROM pyq_question_group_links
                WHERE group_id IN (SELECT id FROM pyq_question_groups WHERE run_id = ?)
                """,
                (runs[0][0],),
            ).fetchone()[0]
        self.assertEqual(group_count, 3)
        self.assertEqual(link_count, 4)

    def test_different_subject_creates_separate_run(self) -> None:
        from app.pyq_analysis.service import analyse_subject

        insert_document(
            relative_path='Machine Learning/Paper_01.pdf',
            file_hash='hash-ml-1',
            content='Q1 Explain supervised learning with examples. [8]\n'
                    'Q2 Describe decision tree splitting. [5]',
            subject='Machine Learning',
        )
        _, user_id = self.client_with_user_id()

        deep_learning = analyse_subject(CONTEXT, user_id)
        machine_learning_context = {**CONTEXT, 'subject': 'Machine Learning'}
        machine_learning = analyse_subject(machine_learning_context, user_id)

        self.assertEqual(deep_learning['summary']['groupCount'], 3)
        self.assertEqual(machine_learning['summary']['candidatePapers'], 1)
        self.assertEqual(machine_learning['summary']['groupCount'], 2)

        with closing(sqlite3.connect(TEST_ROOT / 'examprep.db')) as connection:
            rows = connection.execute(
                """
                SELECT subject, COUNT(*)
                FROM pyq_analysis_runs
                WHERE user_id = ?
                GROUP BY subject
                ORDER BY subject
                """,
                (user_id,),
            ).fetchall()
        self.assertEqual(rows, [('Deep Learning', 1), ('Machine Learning', 1)])

    def test_results_missing_returns_not_found_and_status_not_started(self) -> None:
        client = self.client_with_user()
        missing = {**CONTEXT, 'subject': 'Unknown Subject'}
        response = client.get('/api/pyq-analysis/results', params=missing)
        self.assertEqual(response.status_code, 404)
        status = client.get('/api/pyq-analysis/status', params=missing)
        self.assertEqual(status.status_code, 200)
        self.assertEqual(status.json()['status'], 'not_started')
