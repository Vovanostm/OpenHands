"""MAO-ARAG inspired orchestrator for adaptive retrieval with V6 quality gates."""

from enum import Enum
from typing import Any, Callable

from openhands.agenthub.rag_agents.anti_stop_system import AntiStopDetector
from openhands.agenthub.rag_agents.quality_gates import (
    ArchitectureValidationGate,
    IntegrationTestGate,
    SmokeTestGate,
)
from openhands.core.logger import openhands_logger as logger
from openhands.rag.monitoring.monitored_delegate import _safe_emit_agent_phase_changed
from openhands.rag.vector_store import DocumentChunk, VectorStore


class RetrievalStrategy(str, Enum):
    """Retrieval strategies for different query complexities."""

    DIRECT_LOOKUP = 'direct_lookup'
    SEMANTIC_SEARCH = 'semantic_search'
    MULTI_HOP = 'multi_hop'


class QueryComplexity(str, Enum):
    """Query complexity levels."""

    SIMPLE = 'simple'
    MODERATE = 'moderate'
    COMPLEX = 'complex'


class RAGOrchestratorAgent:
    """MAO-ARAG inspired orchestrator for adaptive retrieval.

    Dynamically selects retrieval strategies based on query complexity
    and task requirements, balancing quality with latency and cost.
    """

    def __init__(
        self,
        planner,
        extractor,
        qa,
        vector_store: VectorStore | None = None,
        monitoring_emitter=None,
        report_quality_gate_tool=None,
    ):
        """Initialize orchestrator agent.

        Args:
            planner: RAGPlannerAgent instance
            extractor: ExtractorAgent instance
            qa: QAAgent instance
            vector_store: Optional vector store (uses planner's if not provided)
            monitoring_emitter: Optional event emitter for monitoring
            report_quality_gate_tool: Optional quality gate reporting tool
        """
        self.planner = planner
        self.extractor = extractor
        self.qa = qa
        self.vector_store = vector_store or planner.vector_store
        self.monitoring_emitter = monitoring_emitter
        self.report_quality_gate_tool = report_quality_gate_tool

        self.retrieval_strategies: dict[str, Callable] = {
            RetrievalStrategy.DIRECT_LOOKUP: self._direct_lookup_strategy,
            RetrievalStrategy.SEMANTIC_SEARCH: self._semantic_search_strategy,
            RetrievalStrategy.MULTI_HOP: self._multi_hop_strategy,
        }

        self.quality_gates = {
            'gate-5.1': IntegrationTestGate(),
            'gate-6.5': ArchitectureValidationGate(),
            'gate-6.6': SmokeTestGate(),
        }

        self.anti_stop_detector = AntiStopDetector(
            required_phases=[
                'pre-planning',
                'research',
                'architecture',
                'implementation',
                'integration-test',
                'quality-review',
                'architecture-validation',
                'smoke-test',
                'e2e-test',
                'final-validation',
            ]
        )

    async def orchestrate_planning(
        self, user_query: str, enable_validation: bool = True
    ) -> dict[str, Any]:
        """Orchestrate the planning process with adaptive retrieval and quality gates.

        Args:
            user_query: User's planning request
            enable_validation: Enable QA validation

        Returns:
            Dictionary with plan and metadata
        """
        logger.info(
            'Starting orchestrated planning with adaptive RAG and V6 quality gates'
        )

        if self.monitoring_emitter:
            await _safe_emit_agent_phase_changed(
                self.monitoring_emitter,
                agent_id='orchestrator',
                phase='pre-planning',
                status='in_progress',
                progress=0.0,
            )

        complexity = self._assess_complexity(user_query)
        logger.info(f'Assessed query complexity: {complexity}')

        strategy = self._select_strategy(complexity)
        logger.info(f'Selected retrieval strategy: {strategy}')

        architectural_context = await self._execute_retrieval(user_query, strategy)

        self.anti_stop_detector.mark_phase_complete('pre-planning')
        self.anti_stop_detector.mark_phase_complete('research')

        plan_metadata = {
            'complexity': complexity,
            'retrieval_strategy': strategy,
            'context_items': sum(
                len(v) for v in architectural_context.values() if isinstance(v, list)
            ),
            'quality_gates': {},
        }

        formatted_plan = self._format_plan_with_context(
            user_query, architectural_context
        )

        if enable_validation:
            logger.info('Running QA validation on plan')

            if self.monitoring_emitter:
                await _safe_emit_agent_phase_changed(
                    self.monitoring_emitter,
                    agent_id='orchestrator',
                    phase='architecture-validation',
                    status='in_progress',
                    progress=50.0,
                )

            validation_results = await self.qa.validate_plan(formatted_plan)
            plan_metadata['validation'] = validation_results

            gate_6_5 = self.quality_gates['gate-6.5']
            gate_status = await gate_6_5.check(
                {'validation_results': validation_results}
            )
            plan_metadata['quality_gates']['gate-6.5'] = {
                'status': gate_status,
                'evidence': gate_6_5.evidence,
            }

            if self.report_quality_gate_tool:
                await self.report_quality_gate_tool.report_gate(
                    gate_id='gate-6.5',
                    gate_name='Architecture Validation',
                    status=gate_status,
                    evidence=gate_6_5.evidence,
                )

            if validation_results.get('conflicts') or validation_results.get(
                'security_issues'
            ):
                logger.warning('Plan has validation issues')
                formatted_plan = self._annotate_plan_with_validation(
                    formatted_plan, validation_results
                )

            self.anti_stop_detector.mark_phase_complete('architecture-validation')

        detection_result = self.anti_stop_detector.detect_premature_stop(
            formatted_plan, 'final-validation'
        )
        if detection_result.get('detected'):
            logger.warning(f'Premature stop detected: {detection_result}')

        if self.monitoring_emitter:
            await _safe_emit_agent_phase_changed(
                self.monitoring_emitter,
                agent_id='orchestrator',
                phase='final-validation',
                status='completed',
                progress=100.0,
            )

        logger.info('Orchestrated planning complete')

        return {
            'plan': formatted_plan,
            'metadata': plan_metadata,
            'context': architectural_context,
        }

    def _assess_complexity(self, query: str) -> QueryComplexity:
        """Assess the complexity of the planning query.

        Args:
            query: Planning query

        Returns:
            Complexity level
        """
        word_count = len(query.split())
        line_count = len(query.split('\n'))

        complexity_indicators = [
            'multiple',
            'various',
            'integrate',
            'refactor',
            'migrate',
            'architecture',
        ]
        indicator_count = sum(
            1 for ind in complexity_indicators if ind in query.lower()
        )

        if word_count > 100 or line_count > 10 or indicator_count >= 3:
            return QueryComplexity.COMPLEX
        elif word_count > 30 or line_count > 3 or indicator_count >= 1:
            return QueryComplexity.MODERATE
        else:
            return QueryComplexity.SIMPLE

    def _select_strategy(self, complexity: QueryComplexity) -> RetrievalStrategy:
        """Select retrieval strategy based on complexity.

        Args:
            complexity: Query complexity

        Returns:
            Selected strategy
        """
        strategy_map = {
            QueryComplexity.SIMPLE: RetrievalStrategy.DIRECT_LOOKUP,
            QueryComplexity.MODERATE: RetrievalStrategy.SEMANTIC_SEARCH,
            QueryComplexity.COMPLEX: RetrievalStrategy.MULTI_HOP,
        }

        return strategy_map.get(complexity, RetrievalStrategy.SEMANTIC_SEARCH)

    async def _execute_retrieval(
        self, query: str, strategy: RetrievalStrategy
    ) -> dict[str, list[DocumentChunk]]:
        """Execute retrieval using the selected strategy.

        Args:
            query: Planning query
            strategy: Retrieval strategy

        Returns:
            Retrieved context
        """
        retrieval_func = self.retrieval_strategies.get(strategy)
        if retrieval_func:
            return await retrieval_func(query)
        else:
            logger.warning(
                f'Unknown strategy {strategy}, falling back to semantic search'
            )
            return await self._semantic_search_strategy(query)

    async def _direct_lookup_strategy(
        self, query: str
    ) -> dict[str, list[DocumentChunk]]:
        """Direct lookup for simple, well-defined queries.

        Args:
            query: Planning query

        Returns:
            Retrieved context
        """
        logger.debug('Using direct lookup strategy')

        context = await self.planner.retrieve_architectural_context(query)

        return {
            'adrs': context.get('adrs', [])[:2],
            'patterns': context.get('patterns', [])[:1],
        }

    async def _semantic_search_strategy(
        self, query: str
    ) -> dict[str, list[DocumentChunk]]:
        """Standard semantic search for moderate complexity.

        Args:
            query: Planning query

        Returns:
            Retrieved context
        """
        logger.debug('Using semantic search strategy')
        return await self.planner.retrieve_architectural_context(query)

    async def _multi_hop_strategy(self, query: str) -> dict[str, list[DocumentChunk]]:
        """Multi-hop retrieval for complex queries with dependencies.

        Args:
            query: Planning query

        Returns:
            Retrieved context
        """
        logger.debug('Using multi-hop strategy')

        initial_context = await self.planner.retrieve_architectural_context(query)

        constraints = await self.extractor.extract_constraints(
            initial_context.get('adrs', []), query
        )

        related_queries = self._generate_related_queries(query, constraints)

        additional_context: dict[str, list[DocumentChunk]] = {
            'adrs': list(initial_context.get('adrs', [])),
            'patterns': list(initial_context.get('patterns', [])),
            'past_plans': list(initial_context.get('past_plans', [])),
        }

        for related_query in related_queries[:2]:
            related_results = await self.planner.retrieve_architectural_context(
                related_query
            )
            additional_context['adrs'].extend(related_results.get('adrs', [])[:2])
            additional_context['patterns'].extend(
                related_results.get('patterns', [])[:1]
            )

        for key in additional_context:
            additional_context[key] = self._deduplicate_chunks(additional_context[key])

        return additional_context

    def _generate_related_queries(
        self, original_query: str, constraints: dict[str, list[str]]
    ) -> list[str]:
        """Generate related queries for multi-hop retrieval.

        Args:
            original_query: Original query
            constraints: Extracted constraints

        Returns:
            List of related queries
        """
        related_queries = []

        if constraints.get('must_have'):
            for requirement in constraints['must_have'][:2]:
                related_queries.append(f'How to implement {requirement}')

        if constraints.get('trade_offs'):
            for trade_off in constraints['trade_offs'][:1]:
                related_queries.append(f'Best practices for {trade_off}')

        return related_queries

    def _deduplicate_chunks(self, chunks: list[DocumentChunk]) -> list[DocumentChunk]:
        """Remove duplicate chunks based on doc_id.

        Args:
            chunks: List of document chunks

        Returns:
            Deduplicated list
        """
        seen_ids = set()
        deduplicated = []

        for chunk in chunks:
            if chunk.doc_id not in seen_ids:
                deduplicated.append(chunk)
                seen_ids.add(chunk.doc_id)

        return deduplicated

    def _format_plan_with_context(
        self, query: str, context: dict[str, list[DocumentChunk]]
    ) -> str:
        """Format the plan with retrieved context.

        Args:
            query: Original query
            context: Retrieved context

        Returns:
            Formatted plan
        """
        formatted_context = self.planner.format_context_for_prompt(context)

        plan = f"""# Planning Task

{query}

{formatted_context}

## Recommended Approach

Based on the architectural context above, the recommended approach should:
1. Follow established patterns from past decisions
2. Leverage existing design patterns where applicable
3. Consider trade-offs documented in ADRs
4. Align with best practices

"""
        return plan

    def _annotate_plan_with_validation(
        self, plan: str, validation_results: dict[str, Any]
    ) -> str:
        """Annotate plan with validation warnings.

        Args:
            plan: Original plan
            validation_results: Validation results

        Returns:
            Annotated plan
        """
        annotations = []

        if validation_results.get('conflicts'):
            annotations.append('\n## ⚠️ ADR Conflicts\n')
            for conflict in validation_results['conflicts']:
                annotations.append(f'- {conflict}\n')

        if validation_results.get('security_issues'):
            annotations.append('\n## 🔒 Security Considerations\n')
            for issue in validation_results['security_issues']:
                annotations.append(f'- {issue}\n')

        if validation_results.get('performance_warnings'):
            annotations.append('\n## ⚡ Performance Considerations\n')
            for warning in validation_results['performance_warnings']:
                annotations.append(f'- {warning}\n')

        if annotations:
            return plan + '\n' + ''.join(annotations)
        else:
            return plan
