#!/usr/bin/env python3
"""Run script for V7 RAG orchestrator with monitoring, quality gates, and anti-stop.

V7 Enhancements (integrated from V6 Game Dev Orchestration):
- Anti-premature-stop detection (prevents "foundation ready" stops)
- Blocking quality gates (Gate 5.1, 6.5, 6.6)
- Real-time monitoring (WebSocket + Streamlit dashboard)
- File change tracking (git-like agent activity log)
- browser-use integration support (Phase 3.5 real UI testing)
- Smoke testing (6 critical tests in 5 min)
- Architecture validation (null safety, initial state checks)

The orchestrator is synchronous - the file watcher runs in a background thread
with its own event loop to avoid the asyncio.run() issue where the watcher
task would be cancelled immediately.

Usage:
    python run_v6_orchestrator.py \\
        --query "Design authentication system" \\
        --conversation-id "auth-$(date +%Y%m%d)" \\
        --watch-path ./workspace \\
        --use-in-memory

    # Monitor: http://localhost:10103/?conversation_id=auth-20260310

Documentation:
- V7_ORCHESTRATOR_GUIDE.md - Full guide with quality gates, monitoring
- V7_INTEGRATION_GUIDE.md - Integration patterns and examples
- V7_IMPROVEMENTS_SUMMARY.md - Quick reference of enhancements
"""

import argparse
import asyncio
import signal
import sys
import threading
from pathlib import Path

from openhands.agenthub.rag_agents import (
    ExtractorAgent,
    QAAgent,
    RAGOrchestratorAgent,
    RAGPlannerAgent,
)
from openhands.agenthub.rag_agents.file_watcher import FileWatcher
from openhands.agenthub.rag_agents.report_quality_gate_tool import ReportQualityGateTool
from openhands.core.config.rag_config import RAGConfig
from openhands.core.logger import openhands_logger as logger
from openhands.rag.management.rag_manager import RAGManager
from openhands.rag.monitoring.event_emitter import RAGEventEmitter


def run_watcher(file_watcher: FileWatcher) -> None:
    """Run file watcher in background thread with its own event loop."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(file_watcher.start())
    loop.run_forever()


def main() -> int:
    """Main entry point for V6 orchestrator."""
    parser = argparse.ArgumentParser(description='Run V6 RAG orchestrator')
    parser.add_argument(
        '--conversation-id',
        default='plan-session-v6',
        help='Conversation ID for monitoring',
    )
    parser.add_argument(
        '--watch-path',
        type=Path,
        default=Path.cwd(),
        help='Path to watch for file changes',
    )
    parser.add_argument(
        '--db-path',
        default='/tmp/rag_monitoring.db',
        help='Path to RAG monitoring SQLite DB',
    )
    parser.add_argument(
        '--query',
        default='Implement caching layer',
        help='Planning query to execute',
    )
    parser.add_argument(
        '--no-watcher',
        action='store_true',
        help='Disable file watcher',
    )
    parser.add_argument(
        '--use-in-memory',
        action='store_true',
        help='Use in-memory vector store (no Qdrant required)',
    )
    args = parser.parse_args()

    # Setup
    config = RAGConfig(use_in_memory_store=args.use_in_memory)
    emitter = RAGEventEmitter(
        conversation_id=args.conversation_id,
        db_path=args.db_path,
    )
    if emitter:
        from openhands.rag.monitoring.monitored_delegate import (
            install_delegation_monitoring,
        )

        install_delegation_monitoring(emitter)
    manager = RAGManager(config)
    vector_store = manager.get_vector_store()

    # Create agents
    planner = RAGPlannerAgent(vector_store)
    extractor = ExtractorAgent()
    qa = QAAgent(vector_store)
    report_quality_gate_tool = ReportQualityGateTool(emitter)
    orchestrator = RAGOrchestratorAgent(
        planner=planner,
        extractor=extractor,
        qa=qa,
        monitoring_emitter=emitter,
        report_quality_gate_tool=report_quality_gate_tool,
    )

    file_watcher: FileWatcher | None = None
    watcher_thread: threading.Thread | None = None

    def cleanup(signum: int | None = None, frame: object | None = None) -> None:
        """Cleanup on exit."""
        nonlocal file_watcher
        if file_watcher:
            file_watcher.running = False
            logger.info('Signaled file watcher to stop')
        if signum is not None:
            sys.exit(0)

    signal.signal(signal.SIGINT, cleanup)
    signal.signal(signal.SIGTERM, cleanup)

    # Start file watcher in background thread with its own event loop
    if not args.no_watcher:
        file_watcher = FileWatcher(
            watch_path=args.watch_path,
            event_emitter=emitter,
        )
        watcher_thread = threading.Thread(
            target=run_watcher,
            args=(file_watcher,),
            daemon=True,
        )
        watcher_thread.start()
        logger.info(f'File watcher started in background (watching {args.watch_path})')

    # Run orchestration (synchronous - uses asyncio.run for the single call)
    try:
        result = asyncio.run(
            orchestrator.orchestrate_planning(
                user_query=args.query,
                enable_validation=True,
            )
        )
        logger.info('Orchestration complete')
        print(
            result.get('plan', '')[:500] + '...'
            if len(result.get('plan', '')) > 500
            else result.get('plan', '')
        )
    except KeyboardInterrupt:
        pass
    finally:
        if file_watcher:
            file_watcher.running = False
            logger.info('Stopped file watcher')

    return 0


if __name__ == '__main__':
    sys.exit(main())
