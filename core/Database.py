"""
Database module for Bump Extractor session state management.

Handles:
- Session configuration (channel, output folder)
- Extraction history tracking
- Resume capability for interrupted sessions
"""

import sqlite3
import os
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Tuple
import threading


class Database:
    """Thread-safe SQLite database manager for bump extraction sessions."""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        """Singleton pattern - only one database instance per application."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """Initialize database connection and create tables if needed."""
        if hasattr(self, '_initialized'):
            return

        self.db_path = self._get_db_path()
        self.conn = None
        self._local = threading.local()
        self._connect()
        self._create_tables()
        self._initialized = True

    def _get_db_path(self) -> Path:
        """Get database file path in user's home directory."""
        app_dir = Path.home() / '.bumpextractor'
        app_dir.mkdir(exist_ok=True)
        return app_dir / 'sessions.db'

    def _get_connection(self) -> sqlite3.Connection:
        """Get thread-local database connection."""
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._local.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            self._local.conn.row_factory = sqlite3.Row
        return self._local.conn

    def _connect(self):
        """Establish main database connection."""
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row

    def _create_tables(self):
        """Create database schema if tables don't exist."""
        cursor = self.conn.cursor()

        # Configuration table - stores app settings
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        ''')

        # Sessions table - tracks video processing sessions
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                video_path TEXT NOT NULL,
                channel_name TEXT NOT NULL,
                output_folder TEXT NOT NULL,
                created_at TEXT NOT NULL,
                last_accessed TEXT NOT NULL,
                status TEXT DEFAULT 'active'
            )
        ''')

        # Extractions table - individual bump extractions
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS extractions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                start_time REAL NOT NULL,
                end_time REAL NOT NULL,
                duration REAL NOT NULL,
                filename TEXT NOT NULL,
                output_path TEXT NOT NULL,
                bump_type TEXT NOT NULL,
                extracted_at TEXT NOT NULL,
                status TEXT DEFAULT 'success',
                FOREIGN KEY (session_id) REFERENCES sessions (id)
            )
        ''')

        # Create indexes for faster queries
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_sessions_status ON sessions(status)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_extractions_session ON extractions(session_id)')

        self.conn.commit()

    # Configuration Management

    def save_config(self, key: str, value: str):
        """Save or update configuration value."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            INSERT OR REPLACE INTO config (key, value, updated_at)
            VALUES (?, ?, ?)
        ''', (key, value, datetime.now().isoformat()))

        conn.commit()

    def get_config(self, key: str, default: Optional[str] = None) -> Optional[str]:
        """Retrieve configuration value."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('SELECT value FROM config WHERE key = ?', (key,))
        row = cursor.fetchone()

        return row['value'] if row else default

    def get_all_config(self) -> Dict[str, str]:
        """Get all configuration values as dictionary."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('SELECT key, value FROM config')
        return {row['key']: row['value'] for row in cursor.fetchall()}

    # Session Management

    def create_session(self, video_path: str, channel_name: str, output_folder: str) -> int:
        """Create new extraction session."""
        conn = self._get_connection()
        cursor = conn.cursor()

        now = datetime.now().isoformat()

        cursor.execute('''
            INSERT INTO sessions (video_path, channel_name, output_folder, created_at, last_accessed, status)
            VALUES (?, ?, ?, ?, ?, 'active')
        ''', (video_path, channel_name, output_folder, now, now))

        conn.commit()
        return cursor.lastrowid

    def get_active_session(self) -> Optional[Dict]:
        """Get most recent active session."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT * FROM sessions
            WHERE status = 'active'
            ORDER BY last_accessed DESC
            LIMIT 1
        ''')

        row = cursor.fetchone()
        return dict(row) if row else None

    def update_session_access(self, session_id: int):
        """Update last accessed timestamp for session."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            UPDATE sessions
            SET last_accessed = ?
            WHERE id = ?
        ''', (datetime.now().isoformat(), session_id))

        conn.commit()

    def close_session(self, session_id: int):
        """Mark session as completed."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            UPDATE sessions
            SET status = 'completed', last_accessed = ?
            WHERE id = ?
        ''', (datetime.now().isoformat(), session_id))

        conn.commit()

    def get_session(self, session_id: int) -> Optional[Dict]:
        """Get specific session by ID."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('SELECT * FROM sessions WHERE id = ?', (session_id,))
        row = cursor.fetchone()

        return dict(row) if row else None

    # Extraction Management

    def add_extraction(
        self,
        session_id: int,
        start_time: float,
        end_time: float,
        filename: str,
        output_path: str,
        bump_type: str
    ) -> int:
        """Record a successful bump extraction."""
        conn = self._get_connection()
        cursor = conn.cursor()

        duration = end_time - start_time

        cursor.execute('''
            INSERT INTO extractions
            (session_id, start_time, end_time, duration, filename, output_path, bump_type, extracted_at, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'success')
        ''', (session_id, start_time, end_time, duration, filename, output_path, bump_type, datetime.now().isoformat()))

        conn.commit()
        return cursor.lastrowid

    def get_session_extractions(self, session_id: int) -> List[Dict]:
        """Get all extractions for a session."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT * FROM extractions
            WHERE session_id = ?
            ORDER BY start_time ASC
        ''', (session_id,))

        return [dict(row) for row in cursor.fetchall()]

    def delete_extraction(self, extraction_id: int):
        """Delete an extraction record."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('DELETE FROM extractions WHERE id = ?', (extraction_id,))
        conn.commit()

    def get_extraction_count(self, session_id: int) -> int:
        """Get count of extractions for a session."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('SELECT COUNT(*) as count FROM extractions WHERE session_id = ?', (session_id,))
        return cursor.fetchone()['count']

    # Cleanup

    def close(self):
        """Close database connections."""
        if hasattr(self._local, 'conn') and self._local.conn:
            self._local.conn.close()

        if self.conn:
            self.conn.close()

    def export_session_csv(self, session_id: int, output_path: str):
        """Export session extractions to CSV file."""
        import csv

        extractions = self.get_session_extractions(session_id)

        if not extractions:
            return

        with open(output_path, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=extractions[0].keys())
            writer.writeheader()
            writer.writerows(extractions)
