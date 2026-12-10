import sqlite3
from contextlib import closing, contextmanager
from typing import Iterator

from .config import get_settings


def _table_columns(connection: sqlite3.Connection, table: str) -> set[str]:
    rows = connection.execute(f"PRAGMA table_info({table})").fetchall()
    return {row[1] for row in rows}


def _ensure_column(connection: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    if column in _table_columns(connection, table):
        return
    connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def _backfill_question_quality(connection: sqlite3.Connection) -> None:
    from .question_quality import resolve_marks, validate_question_text

    question_columns = _table_columns(connection, 'pyq_questions')
    if {'original_marks', 'effective_marks', 'marks_source', 'is_valid', 'invalid_reason'}.issubset(question_columns):
        rows = connection.execute(
            "SELECT id, original_text, marks, original_marks, effective_marks, marks_source, is_valid, invalid_reason FROM pyq_questions"
        ).fetchall()
        for row in rows:
            validation = validate_question_text(row['original_text'] or '')
            original = row['original_marks']
            if original is None and row['marks'] not in (None, 0):
                try:
                    original_candidate = int(row['marks'])
                except Exception:
                    original_candidate = None
                original = original_candidate if original_candidate and original_candidate > 0 else None
            resolved = resolve_marks(original if original is not None else row['marks'])
            effective = row['effective_marks'] if row['effective_marks'] is not None else resolved.effective_marks
            source = row['marks_source'] or resolved.marks_source
            is_valid = 1 if validation.is_valid else 0
            invalid_reason = '' if validation.is_valid else validation.reason
            if not validation.is_valid:
                original = original if original is not None else (row['marks'] if row['marks'] else None)
                effective = None
                source = ''
            else:
                if row['effective_marks'] is None:
                    effective = resolved.effective_marks
                    source = resolved.marks_source
                    original = resolved.original_marks
                else:
                    if not source:
                        source = 'actual' if (original is not None and original > 0) else 'default'
                    if original is None and source == 'actual':
                        original = effective
            connection.execute(
                """
                UPDATE pyq_questions
                SET original_marks = ?, effective_marks = ?, marks_source = ?, is_valid = ?, invalid_reason = ?
                WHERE id = ?
                """,
                (original, effective, source, is_valid, invalid_reason, row['id']),
            )

    group_columns = _table_columns(connection, 'pyq_question_groups')
    if {'original_marks', 'effective_marks', 'marks_source'}.issubset(group_columns):
        rows = connection.execute(
            """
            SELECT g.id, g.marks, g.original_marks, g.effective_marks, g.marks_source,
                   q.original_marks AS q_original, q.effective_marks AS q_effective,
                   q.marks_source AS q_source, q.is_valid AS q_valid
            FROM pyq_question_groups g
            LEFT JOIN pyq_questions q ON q.id = g.representative_question_id
            """
        ).fetchall()
        for row in rows:
            if row['q_valid'] == 0:
                connection.execute(
                    "UPDATE pyq_question_groups SET original_marks = ?, effective_marks = NULL, marks_source = '' WHERE id = ?",
                    (row['q_original'], row['id']),
                )
                continue
            original = row['original_marks'] if row['original_marks'] is not None else row['q_original']
            effective = row['effective_marks'] if row['effective_marks'] is not None else row['q_effective']
            source = row['marks_source'] or (row['q_source'] or '')
            if effective is None:
                resolved = resolve_marks(original if original is not None else row['marks'])
                original, effective, source = resolved.original_marks, resolved.effective_marks, resolved.marks_source
            if not source:
                source = 'actual' if (original is not None and original > 0) else 'default'
            connection.execute(
                "UPDATE pyq_question_groups SET original_marks = ?, effective_marks = ?, marks_source = ? WHERE id = ?",
                (original, effective, source, row['id']),
            )

    section_columns = _table_columns(connection, 'section_b_questions')
    if {'original_marks', 'effective_marks', 'marks_source', 'is_valid', 'invalid_reason'}.issubset(section_columns):
        rows = connection.execute(
            "SELECT id, question_text, marks, original_marks, effective_marks, marks_source, is_valid FROM section_b_questions"
        ).fetchall()
        for row in rows:
            validation = validate_question_text(row['question_text'] or '')
            resolved = resolve_marks(row['original_marks'] if row['original_marks'] is not None else row['marks'])
            original = row['original_marks'] if row['original_marks'] is not None else resolved.original_marks
            effective = row['effective_marks'] if row['effective_marks'] is not None else resolved.effective_marks
            source = row['marks_source'] or resolved.marks_source
            is_valid = 1 if validation.is_valid else 0
            invalid_reason = '' if validation.is_valid else validation.reason
            if not validation.is_valid:
                effective = None
                source = ''
            connection.execute(
                """
                UPDATE section_b_questions
                SET original_marks = ?, effective_marks = ?, marks_source = ?, is_valid = ?, invalid_reason = ?
                WHERE id = ?
                """,
                (original, effective, source, is_valid, invalid_reason, row['id']),
            )

    answer_columns = _table_columns(connection, 'answer_generation_items')
    if {'original_marks', 'effective_marks', 'marks_source'}.issubset(answer_columns):
        rows = connection.execute(
            "SELECT id, marks, original_marks, effective_marks, marks_source FROM answer_generation_items"
        ).fetchall()
        for row in rows:
            original = row['original_marks'] if row['original_marks'] is not None else (row['marks'] if row['marks'] not in (None, 0) else None)
            effective = row['effective_marks'] if row['effective_marks'] is not None else row['marks']
            source = row['marks_source'] or ('actual' if original is not None and original > 0 else 'default')
            if effective is None or (isinstance(effective, int) and effective <= 0):
                resolved = resolve_marks(original)
                original, effective, source = resolved.original_marks, resolved.effective_marks, resolved.marks_source
            connection.execute(
                "UPDATE answer_generation_items SET original_marks = ?, effective_marks = ?, marks_source = ? WHERE id = ?",
                (original, effective, source, row['id']),
            )


def initialize_database() -> None:
    settings = get_settings()
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(settings.database_path)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute('PRAGMA foreign_keys = ON')
        connection.execute('PRAGMA journal_mode = WAL')
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            'CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email COLLATE NOCASE)'
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                revoked_at TEXT,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            'CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id)'
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS academic_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL CHECK(length(trim(name)) > 0),
                branch_id TEXT NOT NULL CHECK(length(trim(branch_id)) > 0),
                branch_label TEXT NOT NULL,
                year TEXT NOT NULL CHECK(length(trim(year)) > 0),
                pattern TEXT NOT NULL CHECK(length(trim(pattern)) > 0),
                semester TEXT NOT NULL CHECK(length(trim(semester)) > 0),
                subject TEXT NOT NULL CHECK(length(trim(subject)) > 0),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            'CREATE UNIQUE INDEX IF NOT EXISTS idx_academic_profiles_user_id '
            'ON academic_profiles(user_id)'
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS syllabus_documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_path TEXT NOT NULL,
                relative_path TEXT NOT NULL UNIQUE,
                file_name TEXT NOT NULL,
                file_hash TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                branch_id TEXT NOT NULL,
                branch_label TEXT NOT NULL,
                academic_year TEXT NOT NULL,
                pattern TEXT NOT NULL,
                semester_scope TEXT NOT NULL DEFAULT '',
                page_count INTEGER NOT NULL DEFAULT 0,
                text_char_count INTEGER NOT NULL DEFAULT 0,
                subject_count INTEGER NOT NULL DEFAULT 0,
                extraction_status TEXT NOT NULL,
                extraction_error TEXT NOT NULL DEFAULT '',
                requires_ocr INTEGER NOT NULL DEFAULT 0,
                ingested_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            'CREATE INDEX IF NOT EXISTS idx_syllabus_documents_catalog '
            'ON syllabus_documents(branch_id, academic_year, pattern, extraction_status)'
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS syllabus_document_text (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                syllabus_document_id INTEGER NOT NULL UNIQUE,
                content TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                FOREIGN KEY(syllabus_document_id) REFERENCES syllabus_documents(id)
                    ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS syllabus_subjects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                syllabus_document_id INTEGER NOT NULL,
                branch_id TEXT NOT NULL,
                branch_label TEXT NOT NULL,
                academic_year TEXT NOT NULL,
                pattern TEXT NOT NULL,
                semester TEXT NOT NULL,
                course_code TEXT NOT NULL DEFAULT '',
                subject_name TEXT NOT NULL,
                normalized_subject TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'table',
                created_at TEXT NOT NULL,
                FOREIGN KEY(syllabus_document_id) REFERENCES syllabus_documents(id)
                    ON DELETE CASCADE,
                UNIQUE(syllabus_document_id, semester, normalized_subject)
            )
            """
        )
        connection.execute(
            'CREATE INDEX IF NOT EXISTS idx_syllabus_subjects_catalog '
            'ON syllabus_subjects(branch_id, academic_year, pattern, semester)'
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS pyq_documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_path TEXT NOT NULL,
                relative_path TEXT NOT NULL UNIQUE,
                file_name TEXT NOT NULL,
                file_hash TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                branch_id TEXT NOT NULL,
                branch_label TEXT NOT NULL,
                academic_year TEXT NOT NULL,
                pattern TEXT NOT NULL,
                subject TEXT NOT NULL,
                normalized_subject TEXT NOT NULL,
                paper_label TEXT NOT NULL,
                page_count INTEGER NOT NULL DEFAULT 0,
                text_char_count INTEGER NOT NULL DEFAULT 0,
                extraction_status TEXT NOT NULL,
                extraction_error TEXT NOT NULL DEFAULT '',
                requires_ocr INTEGER NOT NULL DEFAULT 0,
                ingested_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            'CREATE INDEX IF NOT EXISTS idx_pyq_documents_catalog '
            'ON pyq_documents(branch_id, academic_year, pattern, normalized_subject)'
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS pyq_document_text (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pyq_document_id INTEGER NOT NULL UNIQUE,
                content TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                FOREIGN KEY(pyq_document_id) REFERENCES pyq_documents(id)
                    ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS pyq_analysis_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                branch_id TEXT NOT NULL,
                academic_year TEXT NOT NULL,
                pattern TEXT NOT NULL,
                semester TEXT NOT NULL,
                subject TEXT NOT NULL,
                candidate_papers INTEGER NOT NULL DEFAULT 0,
                eligible_papers INTEGER NOT NULL DEFAULT 0,
                successfully_analysed INTEGER NOT NULL DEFAULT 0,
                partially_analysed INTEGER NOT NULL DEFAULT 0,
                failed_papers INTEGER NOT NULL DEFAULT 0,
                ocr_required_papers INTEGER NOT NULL DEFAULT 0,
                total_questions INTEGER NOT NULL DEFAULT 0,
                group_count INTEGER NOT NULL DEFAULT 0,
                similarity_threshold REAL NOT NULL DEFAULT 0.55,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(user_id, branch_id, academic_year, pattern, semester, subject),
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS pyq_questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL,
                question_key TEXT NOT NULL UNIQUE,
                branch_id TEXT NOT NULL,
                academic_year TEXT NOT NULL,
                pattern TEXT NOT NULL,
                subject TEXT NOT NULL,
                question_number TEXT NOT NULL DEFAULT '',
                marks INTEGER NOT NULL DEFAULT 0,
                original_text TEXT NOT NULL,
                normalized_text TEXT NOT NULL,
                page_number INTEGER NOT NULL DEFAULT 1,
                uncertain INTEGER NOT NULL DEFAULT 0,
                warning TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY(document_id) REFERENCES pyq_documents(id) ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            'CREATE INDEX IF NOT EXISTS idx_pyq_questions_context '
            'ON pyq_questions(branch_id, academic_year, pattern, subject)'
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS pyq_question_groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                representative_question_id INTEGER NOT NULL,
                normalized_text TEXT NOT NULL,
                frequency REAL NOT NULL DEFAULT 0,
                paper_count INTEGER NOT NULL DEFAULT 0,
                priority TEXT NOT NULL DEFAULT 'Not Found',
                marks INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY(run_id) REFERENCES pyq_analysis_runs(id) ON DELETE CASCADE,
                FOREIGN KEY(representative_question_id) REFERENCES pyq_questions(id)
                    ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS pyq_question_group_links (
                group_id INTEGER NOT NULL,
                question_id INTEGER NOT NULL,
                PRIMARY KEY(group_id, question_id),
                FOREIGN KEY(group_id) REFERENCES pyq_question_groups(id) ON DELETE CASCADE,
                FOREIGN KEY(question_id) REFERENCES pyq_questions(id) ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS section_b_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                branch_id TEXT NOT NULL,
                academic_year TEXT NOT NULL,
                pattern TEXT NOT NULL,
                semester TEXT NOT NULL,
                subject TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'queued',
                stage TEXT NOT NULL DEFAULT '',
                model TEXT NOT NULL DEFAULT '',
                syllabus_document_id INTEGER,
                unit_count INTEGER NOT NULL DEFAULT 0,
                question_count INTEGER NOT NULL DEFAULT 0,
                error TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(user_id, branch_id, academic_year, pattern, semester, subject),
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY(syllabus_document_id) REFERENCES syllabus_documents(id)
                    ON DELETE SET NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS section_b_questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                unit_number TEXT NOT NULL,
                topic_name TEXT NOT NULL,
                question_text TEXT NOT NULL,
                normalized_text TEXT NOT NULL,
                marks INTEGER NOT NULL DEFAULT 0,
                priority TEXT NOT NULL DEFAULT 'Medium',
                source TEXT NOT NULL DEFAULT 'Syllabus Based / Non-PYQ',
                model TEXT NOT NULL DEFAULT '',
                group_key TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY(run_id) REFERENCES section_b_runs(id) ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            'CREATE INDEX IF NOT EXISTS idx_section_b_questions_run '
            'ON section_b_questions(run_id)'
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS question_selections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                branch_id TEXT NOT NULL,
                academic_year TEXT NOT NULL,
                pattern TEXT NOT NULL,
                semester TEXT NOT NULL,
                subject TEXT NOT NULL,
                question_key TEXT NOT NULL,
                section TEXT NOT NULL DEFAULT 'A',
                source_question_id INTEGER NOT NULL DEFAULT 0,
                question_text TEXT NOT NULL DEFAULT '',
                marks INTEGER NOT NULL DEFAULT 0,
                original_marks INTEGER,
                effective_marks INTEGER NOT NULL DEFAULT 0,
                marks_source TEXT NOT NULL DEFAULT '',
                priority TEXT NOT NULL DEFAULT '',
                unit_number TEXT NOT NULL DEFAULT '',
                topic_name TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(user_id, branch_id, academic_year, pattern, semester, subject, question_key),
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            'CREATE INDEX IF NOT EXISTS idx_question_selections_context '
            'ON question_selections(user_id, branch_id, academic_year, pattern, semester, subject)'
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS answer_generation_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                branch_id TEXT NOT NULL,
                academic_year TEXT NOT NULL,
                pattern TEXT NOT NULL,
                semester TEXT NOT NULL,
                subject TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'queued',
                stage TEXT NOT NULL DEFAULT '',
                model TEXT NOT NULL DEFAULT '',
                selection_signature TEXT NOT NULL DEFAULT '',
                selected_count INTEGER NOT NULL DEFAULT 0,
                completed_count INTEGER NOT NULL DEFAULT 0,
                failed_count INTEGER NOT NULL DEFAULT 0,
                error TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(user_id, branch_id, academic_year, pattern, semester, subject),
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS answer_generation_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                question_key TEXT NOT NULL,
                section TEXT NOT NULL,
                source_question_id INTEGER NOT NULL,
                question_text TEXT NOT NULL,
                marks INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'queued',
                answer_json TEXT NOT NULL DEFAULT '',
                sources_json TEXT NOT NULL DEFAULT '[]',
                edited INTEGER NOT NULL DEFAULT 0,
                error TEXT NOT NULL DEFAULT '',
                model TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT,
                UNIQUE(run_id, question_key, marks),
                FOREIGN KEY(run_id) REFERENCES answer_generation_runs(id)
                    ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            'CREATE INDEX IF NOT EXISTS idx_answer_generation_items_run '
            'ON answer_generation_items(run_id)'
        )
        _ensure_column(connection, 'pyq_questions', 'original_marks', 'INTEGER')
        _ensure_column(connection, 'pyq_questions', 'effective_marks', 'INTEGER')
        _ensure_column(connection, 'pyq_questions', 'marks_source', "TEXT NOT NULL DEFAULT ''")
        _ensure_column(connection, 'pyq_questions', 'is_valid', 'INTEGER NOT NULL DEFAULT 1')
        _ensure_column(connection, 'pyq_questions', 'invalid_reason', "TEXT NOT NULL DEFAULT ''")

        _ensure_column(connection, 'pyq_question_groups', 'original_marks', 'INTEGER')
        _ensure_column(connection, 'pyq_question_groups', 'effective_marks', 'INTEGER')
        _ensure_column(connection, 'pyq_question_groups', 'marks_source', "TEXT NOT NULL DEFAULT ''")

        _ensure_column(connection, 'section_b_questions', 'original_marks', 'INTEGER')
        _ensure_column(connection, 'section_b_questions', 'effective_marks', 'INTEGER')
        _ensure_column(connection, 'section_b_questions', 'marks_source', "TEXT NOT NULL DEFAULT ''")
        _ensure_column(connection, 'section_b_questions', 'is_valid', 'INTEGER NOT NULL DEFAULT 1')
        _ensure_column(connection, 'section_b_questions', 'invalid_reason', "TEXT NOT NULL DEFAULT ''")

        _ensure_column(connection, 'answer_generation_items', 'original_marks', 'INTEGER')
        _ensure_column(connection, 'answer_generation_items', 'effective_marks', 'INTEGER')
        _ensure_column(connection, 'answer_generation_items', 'marks_source', "TEXT NOT NULL DEFAULT ''")
        _ensure_column(connection, 'answer_generation_items', 'provider_used', "TEXT NOT NULL DEFAULT ''")

        _backfill_question_quality(connection)
        connection.commit()


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    settings = get_settings()
    connection = sqlite3.connect(settings.database_path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA foreign_keys = ON')
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == '__main__':
    initialize_database()
    print('Database schema is up to date.')
