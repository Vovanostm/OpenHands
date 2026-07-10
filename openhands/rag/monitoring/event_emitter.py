"""Event emitter for RAG orchestration monitoring."""

import sqlite3
from datetime import datetime
from typing import Any

from openhands.core.logger import openhands_logger as logger


class RAGEventEmitter:
    """Emits monitoring events for RAG orchestration."""

    def __init__(
        self, conversation_id: str, db_path: str = '/tmp/openhands_monitoring.db'
    ):
        """Initialize event emitter.

        Args:
            conversation_id: Unique conversation identifier
            db_path: Path to SQLite database
        """
        self.conversation_id = conversation_id
        self.db_path = db_path
        self._init_database()

    def _init_database(self):
        """Initialize SQLite database schema."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                event_type TEXT NOT NULL,
                agent_id TEXT,
                data JSON
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS agents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                agent_id TEXT NOT NULL,
                phase TEXT,
                status TEXT,
                progress REAL,
                last_activity TEXT,
                UNIQUE(conversation_id, agent_id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS files_changed (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                file_path TEXT NOT NULL,
                agent_id TEXT,
                change_type TEXT,
                lines_added INTEGER,
                lines_deleted INTEGER
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS quality_gates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                gate_id TEXT NOT NULL,
                gate_name TEXT,
                status TEXT,
                evidence JSON
            )
        """)

        conn.commit()
        conn.close()
        logger.info(f'Monitoring database initialized: {self.db_path}')

    async def emit_agent_phase_changed(
        self, agent_id: str, phase: str, status: str, progress: float = 0.0
    ):
        """Emit agent phase change event.

        Args:
            agent_id: Agent identifier
            phase: Phase name
            status: Agent status (in_progress, completed, failed)
            progress: Progress percentage (0-100)
        """
        timestamp = datetime.now().isoformat()

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT OR REPLACE INTO agents (conversation_id, agent_id, phase, status, progress, last_activity)
            VALUES (?, ?, ?, ?, ?, ?)
        """,
            (self.conversation_id, agent_id, phase, status, progress, timestamp),
        )

        cursor.execute(
            """
            INSERT INTO events (conversation_id, timestamp, event_type, agent_id, data)
            VALUES (?, ?, ?, ?, ?)
        """,
            (
                self.conversation_id,
                timestamp,
                'agent_phase_changed',
                agent_id,
                str({'phase': phase, 'status': status, 'progress': progress}),
            ),
        )

        conn.commit()
        conn.close()

        logger.info(f'{agent_id} → {phase} ({status}, {progress}%)')

    async def emit_delegation_started(
        self, agent_id: str, phase: str, status: str, progress: float = 0.0
    ) -> None:
        """Emit delegation started event (alias for emit_agent_phase_changed).

        Provided for compatibility with emitters that expect this interface.
        """
        await self.emit_agent_phase_changed(
            agent_id=agent_id, phase=phase, status=status, progress=progress
        )

    async def emit_file_edited(
        self,
        file_path: str,
        agent_id: str,
        change_type: str = 'modified',
        lines_added: int = 0,
        lines_deleted: int = 0,
    ):
        """Emit file edited event.

        Args:
            file_path: Relative file path
            agent_id: Agent that made the change
            change_type: created, modified, or deleted
            lines_added: Number of lines added
            lines_deleted: Number of lines deleted
        """
        timestamp = datetime.now().isoformat()

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO files_changed (conversation_id, timestamp, file_path, agent_id, change_type, lines_added, lines_deleted)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
            (
                self.conversation_id,
                timestamp,
                file_path,
                agent_id,
                change_type,
                lines_added,
                lines_deleted,
            ),
        )

        cursor.execute(
            """
            INSERT INTO events (conversation_id, timestamp, event_type, agent_id, data)
            VALUES (?, ?, ?, ?, ?)
        """,
            (
                self.conversation_id,
                timestamp,
                'file_edited',
                agent_id,
                str(
                    {
                        'file_path': file_path,
                        'change_type': change_type,
                        'lines_added': lines_added,
                        'lines_deleted': lines_deleted,
                    }
                ),
            ),
        )

        conn.commit()
        conn.close()

        logger.debug(f'{agent_id} {change_type} {file_path}')

    async def emit_quality_gate_checked(
        self, gate_id: str, gate_name: str, status: str, evidence: dict[str, Any]
    ):
        """Emit quality gate checked event.

        Args:
            gate_id: Gate identifier
            gate_name: Gate name
            status: pass, fail, or blocked
            evidence: Evidence dictionary
        """
        timestamp = datetime.now().isoformat()

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO quality_gates (conversation_id, timestamp, gate_id, gate_name, status, evidence)
            VALUES (?, ?, ?, ?, ?, ?)
        """,
            (
                self.conversation_id,
                timestamp,
                gate_id,
                gate_name,
                status,
                str(evidence),
            ),
        )

        cursor.execute(
            """
            INSERT INTO events (conversation_id, timestamp, event_type, agent_id, data)
            VALUES (?, ?, ?, ?, ?)
        """,
            (
                self.conversation_id,
                timestamp,
                'quality_gate_checked',
                'orchestrator',
                str({'gate_id': gate_id, 'gate_name': gate_name, 'status': status}),
            ),
        )

        conn.commit()
        conn.close()

        logger.info(f'Gate {gate_id} ({gate_name}): {status.upper()}')
