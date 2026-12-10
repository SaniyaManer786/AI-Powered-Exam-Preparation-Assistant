import os
import shutil
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

TEST_ROOT = Path(tempfile.mkdtemp(prefix='examprep-phase2-tests-'))
os.environ['EXAMPREP_DB_PATH'] = str(TEST_ROOT / 'examprep.db')

from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.database import initialize_database  # noqa: E402
import main  # noqa: E402

initialize_database()

PROFILE_PAYLOAD = {
    'name': 'Aarav Sharma',
    'branchId': 'COMP',
    'branchLabel': 'COMP - Computer Engineering',
    'year': 'TE',
    'pattern': '2019 Pattern',
    'semester': 'Semester 5',
    'subject': 'Database Management Systems',
}


CLIENTS: list[TestClient] = []


def new_client() -> TestClient:
    client = TestClient(main.app)
    CLIENTS.append(client)
    return client


def register_and_login(email: str) -> TestClient:
    client = new_client()
    signup = client.post(
        '/api/auth/signup',
        json={
            'name': 'Test User',
            'email': email,
            'password': 'secret123',
            'confirmPassword': 'secret123',
        },
    )
    assert signup.status_code == 201, signup.text
    login = client.post(
        '/api/auth/login', json={'email': email, 'password': 'secret123'}
    )
    assert login.status_code == 200, login.text
    return client


class Phase2DatabaseAndApiTests(unittest.TestCase):
    def tearDown(self) -> None:
        for client in CLIENTS:
            client.close()
        CLIENTS.clear()

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(TEST_ROOT, ignore_errors=True)

    def test_migration_preserves_existing_users_and_adds_profile_table(self) -> None:
        legacy_path = TEST_ROOT / 'legacy.db'
        with closing(sqlite3.connect(legacy_path)) as connection:
            connection.execute(
                """
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                'CREATE UNIQUE INDEX idx_users_email ON users(email COLLATE NOCASE)'
            )
            connection.execute(
                'INSERT INTO users (name, email, password_hash, created_at) '
                "VALUES ('Legacy User', 'legacy@example.com', 'hash', '2026-01-01T00:00:00')"
            )
            connection.commit()

        settings = get_settings()
        with patch.object(settings, 'database_path', legacy_path):
            initialize_database()

        with closing(sqlite3.connect(legacy_path)) as connection:
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            user_count = connection.execute('SELECT COUNT(*) FROM users').fetchone()[0]
            columns = [
                row[1]
                for row in connection.execute('PRAGMA table_info(academic_profiles)')
            ]
            indexes = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'index'"
                )
            }
        self.assertIn('users', tables)
        self.assertIn('sessions', tables)
        self.assertIn('academic_profiles', tables)
        self.assertEqual(user_count, 1)
        self.assertEqual(
            columns,
            [
                'id',
                'user_id',
                'name',
                'branch_id',
                'branch_label',
                'year',
                'pattern',
                'semester',
                'subject',
                'created_at',
                'updated_at',
            ],
        )
        self.assertIn('idx_academic_profiles_user_id', indexes)

    def test_unauthenticated_profile_access_is_rejected(self) -> None:
        client = new_client()
        self.assertEqual(client.get('/api/academic/profile').status_code, 401)
        self.assertEqual(
            client.post('/api/academic/profile', json=PROFILE_PAYLOAD).status_code, 401
        )
        self.assertEqual(
            client.put('/api/academic/profile', json=PROFILE_PAYLOAD).status_code, 401
        )

    def test_create_fetch_update_and_duplicate_prevention(self) -> None:
        client = register_and_login('profile@example.com')
        with closing(sqlite3.connect(get_settings().database_path)) as connection:
            count_before = connection.execute(
                'SELECT COUNT(*) FROM academic_profiles'
            ).fetchone()[0]
        missing = client.get('/api/academic/profile')
        self.assertEqual(missing.status_code, 404)
        self.assertIn('No academic profile', missing.json()['detail'])

        created = client.post('/api/academic/profile', json=PROFILE_PAYLOAD)
        self.assertEqual(created.status_code, 201, created.text)
        body = created.json()
        self.assertEqual(body['branchId'], 'COMP')
        self.assertEqual(body['name'], 'Aarav Sharma')
        self.assertEqual(body['branchLabel'], 'COMP - Computer Engineering')
        self.assertIn('createdAt', body)
        self.assertIn('updatedAt', body)

        duplicate = client.post('/api/academic/profile', json=PROFILE_PAYLOAD)
        self.assertEqual(duplicate.status_code, 409)
        self.assertIn('already exists', duplicate.json()['detail'])

        with closing(sqlite3.connect(get_settings().database_path)) as connection:
            count = connection.execute(
                'SELECT COUNT(*) FROM academic_profiles'
            ).fetchone()[0]
        self.assertEqual(count, count_before + 1)

        fetched = client.get('/api/academic/profile')
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.json()['subject'], PROFILE_PAYLOAD['subject'])

        updated_payload = {**PROFILE_PAYLOAD, 'semester': 'Semester 6', 'name': 'A. Sharma'}
        updated = client.put('/api/academic/profile', json=updated_payload)
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()['semester'], 'Semester 6')
        self.assertEqual(updated.json()['name'], 'A. Sharma')
        self.assertEqual(client.get('/api/academic/profile').json()['name'], 'A. Sharma')

    def test_invalid_payload_is_rejected(self) -> None:
        client = register_and_login('invalid@example.com')
        for field in ('name', 'branchId', 'year', 'pattern', 'semester', 'subject'):
            payload = {**PROFILE_PAYLOAD, field: '   '}
            response = client.post('/api/academic/profile', json=payload)
            self.assertEqual(response.status_code, 422, f'{field}: {response.text}')

        missing_field = {key: value for key, value in PROFILE_PAYLOAD.items() if key != 'subject'}
        self.assertEqual(
            client.post('/api/academic/profile', json=missing_field).status_code, 422
        )

    def test_users_cannot_access_or_modify_each_others_profiles(self) -> None:
        first = register_and_login('first@example.com')
        second = register_and_login('second@example.com')
        with closing(sqlite3.connect(get_settings().database_path)) as connection:
            count_before = connection.execute(
                'SELECT COUNT(*) FROM academic_profiles'
            ).fetchone()[0]

        self.assertEqual(
            first.post('/api/academic/profile', json=PROFILE_PAYLOAD).status_code, 201
        )
        other_payload = {**PROFILE_PAYLOAD, 'name': 'Second Student', 'subject': 'Networks'}
        self.assertEqual(
            second.post('/api/academic/profile', json=other_payload).status_code, 201
        )

        self.assertEqual(second.get('/api/academic/profile').json()['name'], 'Second Student')
        forbidden_update = second.put(
            '/api/academic/profile', json={**PROFILE_PAYLOAD, 'name': 'Hacked'}
        )
        self.assertEqual(forbidden_update.status_code, 200)
        self.assertEqual(first.get('/api/academic/profile').json()['name'], 'Aarav Sharma')
        self.assertEqual(second.get('/api/academic/profile').json()['name'], 'Hacked')

        with closing(sqlite3.connect(get_settings().database_path)) as connection:
            count = connection.execute(
                'SELECT COUNT(*) FROM academic_profiles'
            ).fetchone()[0]
        self.assertEqual(count, count_before + 2)

    def test_phase1_auth_signup_login_logout_and_session_restore(self) -> None:
        client = new_client()
        payload = {
            'name': 'Phase One User',
            'email': 'phase1@example.com',
            'password': 'secret123',
            'confirmPassword': 'secret123',
        }
        self.assertEqual(client.post('/api/auth/signup', json=payload).status_code, 201)
        duplicate = client.post('/api/auth/signup', json=payload)
        self.assertEqual(duplicate.status_code, 409)

        wrong = client.post(
            '/api/auth/login', json={'email': 'phase1@example.com', 'password': 'wrongpass'}
        )
        self.assertEqual(wrong.status_code, 401)

        login = client.post(
            '/api/auth/login', json={'email': 'phase1@example.com', 'password': 'secret123'}
        )
        self.assertEqual(login.status_code, 200)
        self.assertEqual(client.get('/api/auth/me').status_code, 200)

        token = client.cookies.get(get_settings().cookie_name)
        self.assertTrue(token)
        restored = new_client()
        restored.cookies.set(get_settings().cookie_name, token)
        self.assertEqual(restored.get('/api/auth/me').status_code, 200)
        self.assertEqual(restored.post('/api/academic/profile', json=PROFILE_PAYLOAD).status_code, 201)

        self.assertEqual(client.post('/api/auth/logout').status_code, 200)
        self.assertEqual(client.get('/api/auth/me').status_code, 401)
        self.assertEqual(client.get('/api/academic/profile').status_code, 401)


if __name__ == '__main__':
    unittest.main(verbosity=2)
