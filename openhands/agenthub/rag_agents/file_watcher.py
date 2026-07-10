"""File watcher for tracking file changes during orchestration."""

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any

from openhands.core.logger import openhands_logger as logger


class FileWatcher:
    """Watches for file changes and emits monitoring events."""

    def __init__(
        self,
        watch_path: Path,
        event_emitter=None,
        poll_interval: float = 2.0,
    ):
        """Initialize file watcher.

        Args:
            watch_path: Path to watch for changes
            event_emitter: Optional event emitter for monitoring
            poll_interval: Polling interval in seconds
        """
        self.watch_path = Path(watch_path)
        self.event_emitter = event_emitter
        self.poll_interval = poll_interval
        self.running = False
        self._file_states: dict[Path, dict[str, Any]] = {}

    async def start(self):
        """Start watching for file changes."""
        self.running = True
        logger.info(f'File watcher started, monitoring {self.watch_path}')

        self._scan_initial_files()

        while self.running:
            try:
                await self._check_changes()
                await asyncio.sleep(self.poll_interval)
            except Exception as e:
                logger.error(f'Error in file watcher: {e}')
                await asyncio.sleep(self.poll_interval)

    def _scan_initial_files(self):
        """Scan initial file state."""
        if not self.watch_path.exists():
            logger.warning(f'Watch path does not exist: {self.watch_path}')
            return

        for file_path in self.watch_path.rglob('*'):
            if file_path.is_file() and not self._should_ignore(file_path):
                try:
                    stat = file_path.stat()
                    self._file_states[file_path] = {
                        'size': stat.st_size,
                        'mtime': stat.st_mtime,
                        'exists': True,
                    }
                except Exception:
                    pass

    async def _check_changes(self):
        """Check for file changes."""
        if not self.watch_path.exists():
            return

        current_files = set()

        for file_path in self.watch_path.rglob('*'):
            if file_path.is_file() and not self._should_ignore(file_path):
                current_files.add(file_path)

                try:
                    stat = file_path.stat()

                    if file_path not in self._file_states:
                        await self._emit_file_created(file_path, stat)
                    elif stat.st_mtime > self._file_states[file_path]['mtime']:
                        await self._emit_file_modified(file_path, stat)

                    self._file_states[file_path] = {
                        'size': stat.st_size,
                        'mtime': stat.st_mtime,
                        'exists': True,
                    }
                except Exception as e:
                    logger.error(f'Error checking {file_path}: {e}')

        for file_path in list(self._file_states.keys()):
            if file_path not in current_files and self._file_states[file_path]['exists']:
                await self._emit_file_deleted(file_path)
                self._file_states[file_path]['exists'] = False

    async def _emit_file_created(self, file_path: Path, stat: Any):
        """Emit file created event.

        Args:
            file_path: Path to created file
            stat: File stat object
        """
        if self.event_emitter:
            await self.event_emitter.emit_file_edited(
                file_path=str(file_path.relative_to(self.watch_path)),
                agent_id='file_watcher',
                change_type='created',
                lines_added=self._count_lines(file_path),
                lines_deleted=0,
            )
        logger.debug(f'File created: {file_path.name}')

    async def _emit_file_modified(self, file_path: Path, stat: Any):
        """Emit file modified event.

        Args:
            file_path: Path to modified file
            stat: File stat object
        """
        if self.event_emitter:
            await self.event_emitter.emit_file_edited(
                file_path=str(file_path.relative_to(self.watch_path)),
                agent_id='file_watcher',
                change_type='modified',
                lines_added=0,
                lines_deleted=0,
            )
        logger.debug(f'File modified: {file_path.name}')

    async def _emit_file_deleted(self, file_path: Path):
        """Emit file deleted event.

        Args:
            file_path: Path to deleted file
        """
        if self.event_emitter:
            await self.event_emitter.emit_file_edited(
                file_path=str(file_path.relative_to(self.watch_path)),
                agent_id='file_watcher',
                change_type='deleted',
                lines_added=0,
                lines_deleted=self._file_states[file_path].get('lines', 0),
            )
        logger.debug(f'File deleted: {file_path.name}')

    def _should_ignore(self, file_path: Path) -> bool:
        """Check if file should be ignored.

        Args:
            file_path: Path to check

        Returns:
            True if file should be ignored
        """
        ignore_patterns = [
            '__pycache__',
            '.pyc',
            '.git',
            'node_modules',
            '.DS_Store',
            '.pytest_cache',
            '.mypy_cache',
            '.ruff_cache',
        ]

        path_str = str(file_path)
        return any(pattern in path_str for pattern in ignore_patterns)

    def _count_lines(self, file_path: Path) -> int:
        """Count lines in a file.

        Args:
            file_path: Path to file

        Returns:
            Number of lines
        """
        try:
            with open(file_path, encoding='utf-8') as f:
                return len(f.readlines())
        except Exception:
            return 0
