"""Delegation monitoring for RAG sub-agents.

Patches RAGOrchestratorAgent to emit lifecycle events when delegating to
planner, extractor, and qa agents. This enables the dashboard Agents tab
to display all active sub-agents, not just the orchestrator.
"""

from typing import Any

from openhands.core.logger import openhands_logger as logger


async def _safe_emit_agent_phase_changed(
    emitter: Any,
    agent_id: str,
    phase: str,
    status: str,
    progress: float = 0.0,
) -> None:
    """Emit agent phase change, gracefully handling emitters that lack the method.

    Some emitters (e.g. MonitoringEventEmitter) may have a different interface
    (e.g. emit_delegation_started) and lack emit_agent_phase_changed. We try
    emit_agent_phase_changed first, then emit_delegation_started as fallback.
    Log a warning instead of failing the delegation when neither is available.
    """
    for method_name in ('emit_agent_phase_changed', 'emit_delegation_started'):
        method = getattr(emitter, method_name, None)
        if method is not None:
            try:
                await method(
                    agent_id=agent_id,
                    phase=phase,
                    status=status,
                    progress=progress,
                )
                return
            except Exception as e:
                logger.warning(
                    'Failed to emit %s for %s/%s: %s',
                    method_name,
                    agent_id,
                    phase,
                    e,
                )
                return
    logger.debug(
        'Emitter has neither emit_agent_phase_changed nor emit_delegation_started; '
        'skipping phase event for %s/%s',
        agent_id,
        phase,
    )


def install_delegation_monitoring(monitoring_emitter: Any) -> None:
    """Install delegation monitoring by patching RAGOrchestratorAgent.

    After this is called, when the orchestrator delegates to planner,
    extractor, or qa agents, lifecycle events (start/complete) are emitted
    so sub-agents appear in the dashboard.

    Args:
        monitoring_emitter: RAGEventEmitter instance for emitting events
    """
    if monitoring_emitter is None:
        return

    from openhands.agenthub.rag_agents.orchestrator_agent import RAGOrchestratorAgent

    _patch_orchestrator(RAGOrchestratorAgent, monitoring_emitter)
    logger.info('Delegation monitoring installed')


def _patch_orchestrator(klass: type, emitter: Any) -> None:
    """Patch orchestrator __init__ to wrap sub-agents with monitored versions."""
    orig_init = klass.__init__  # type: ignore[misc]

    def _patched_init(
        self: Any,
        planner: Any,
        extractor: Any,
        qa: Any,
        vector_store: Any = None,
        monitoring_emitter: Any = None,
        report_quality_gate_tool: Any = None,
    ) -> None:
        orig_init(  # type: ignore[misc]
            self,
            planner=planner,
            extractor=extractor,
            qa=qa,
            vector_store=vector_store,
            monitoring_emitter=monitoring_emitter,
            report_quality_gate_tool=report_quality_gate_tool,
        )
        if monitoring_emitter:
            self.planner = _MonitoredPlanner(planner, monitoring_emitter)
            self.extractor = _MonitoredExtractor(extractor, monitoring_emitter)
            self.qa = _MonitoredQA(qa, monitoring_emitter)

    klass.__init__ = _patched_init


class _MonitoredPlanner:
    """Wrapper that emits lifecycle events when planner methods are called."""

    def __init__(self, delegate: Any, emitter: Any) -> None:
        self._delegate = delegate
        self._emitter = emitter
        self.vector_store = delegate.vector_store

    async def retrieve_architectural_context(
        self, task_description: str
    ) -> dict[str, list]:
        await _safe_emit_agent_phase_changed(
            self._emitter,
            agent_id='planner',
            phase='retrieve_architectural_context',
            status='in_progress',
            progress=0.0,
        )
        try:
            result = await self._delegate.retrieve_architectural_context(
                task_description
            )
            await _safe_emit_agent_phase_changed(
                self._emitter,
                agent_id='planner',
                phase='retrieve_architectural_context',
                status='completed',
                progress=100.0,
            )
            return result
        except Exception:
            await _safe_emit_agent_phase_changed(
                self._emitter,
                agent_id='planner',
                phase='retrieve_architectural_context',
                status='failed',
                progress=0.0,
            )
            raise

    def format_context_for_prompt(self, context: dict) -> str:
        return self._delegate.format_context_for_prompt(context)


class _MonitoredExtractor:
    """Wrapper that emits lifecycle events when extractor methods are called."""

    def __init__(self, delegate: Any, emitter: Any) -> None:
        self._delegate = delegate
        self._emitter = emitter

    async def extract_constraints(
        self, documents: list, context: str
    ) -> dict[str, list[str]]:
        await _safe_emit_agent_phase_changed(
            self._emitter,
            agent_id='extractor',
            phase='extract_constraints',
            status='in_progress',
            progress=0.0,
        )
        try:
            result = await self._delegate.extract_constraints(documents, context)
            await _safe_emit_agent_phase_changed(
                self._emitter,
                agent_id='extractor',
                phase='extract_constraints',
                status='completed',
                progress=100.0,
            )
            return result
        except Exception:
            await _safe_emit_agent_phase_changed(
                self._emitter,
                agent_id='extractor',
                phase='extract_constraints',
                status='failed',
                progress=0.0,
            )
            raise


class _MonitoredQA:
    """Wrapper that emits lifecycle events when QA methods are called."""

    def __init__(self, delegate: Any, emitter: Any) -> None:
        self._delegate = delegate
        self._emitter = emitter
        self.vector_store = delegate.vector_store

    async def validate_plan(self, plan: str) -> dict[str, Any]:
        await _safe_emit_agent_phase_changed(
            self._emitter,
            agent_id='qa',
            phase='validate_plan',
            status='in_progress',
            progress=0.0,
        )
        try:
            result = await self._delegate.validate_plan(plan)
            await _safe_emit_agent_phase_changed(
                self._emitter,
                agent_id='qa',
                phase='validate_plan',
                status='completed',
                progress=100.0,
            )
            return result
        except Exception:
            await _safe_emit_agent_phase_changed(
                self._emitter,
                agent_id='qa',
                phase='validate_plan',
                status='failed',
                progress=0.0,
            )
            raise
