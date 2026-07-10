"""RAG-enhanced planner agent for architectural task planning."""

import re
from typing import Any

from openhands.controller.state.state import State
from openhands.core.logger import openhands_logger as logger
from openhands.events.action import Action
from openhands.rag.vector_store import DocumentChunk, VectorStore


class RAGPlannerAgent:
    """Specialized agent for architectural task planning with RAG support.

    This agent enriches planning context with relevant architectural decisions,
    design patterns, and past planning examples before task decomposition.
    """

    def __init__(self, vector_store: VectorStore):
        """Initialize RAG planner agent.

        Args:
            vector_store: Vector store for knowledge retrieval
        """
        self.vector_store = vector_store
        self._planning_cache: dict[str, dict[str, Any]] = {}

    def _is_initial_planning_step(self, state: State) -> bool:
        """Check if this is the initial planning step.

        Args:
            state: Current agent state

        Returns:
            True if this is the initial planning step
        """
        return len(state.history) <= 2

    async def retrieve_architectural_context(
        self, task_description: str
    ) -> dict[str, list[DocumentChunk]]:
        """Retrieve relevant architectural context for the task.

        Args:
            task_description: Description of the task to plan

        Returns:
            Dictionary with ADRs, patterns, and related context
        """
        if task_description in self._planning_cache:
            logger.debug('Using cached architectural context')
            return self._planning_cache[task_description]

        task_requirements = self._extract_requirements(task_description)
        domain = self._detect_domain(task_requirements)

        logger.info(f"Retrieving architectural context for domain: {domain}")

        adr_results = await self.vector_store.hybrid_search(
            query=task_requirements,
            filters={'status': 'accepted', 'domain': domain, 'collection': 'adr'},
            top_k=5,
        )

        pattern_results = await self.vector_store.search(
            query=task_requirements,
            filters={'type': 'design_pattern', 'collection': 'design_patterns'},
            top_k=3,
        )

        past_plans = await self.vector_store.search(
            query=task_requirements, filters={'collection': 'task_plans'}, top_k=2
        )

        external_knowledge = await self.vector_store.search(
            query=task_requirements, filters={'collection': 'external_kb'}, top_k=3
        )

        context = {
            'adrs': adr_results,
            'patterns': pattern_results,
            'past_plans': past_plans,
            'external_knowledge': external_knowledge,
        }

        self._planning_cache[task_description] = context

        logger.info(
            f"Retrieved context: {len(adr_results)} ADRs, {len(pattern_results)} patterns, "
            f"{len(past_plans)} past plans, {len(external_knowledge)} external knowledge items"
        )

        return context

    def _extract_requirements(self, task_description: str) -> str:
        """Extract key requirements from task description.

        Args:
            task_description: Full task description

        Returns:
            Cleaned requirements text
        """
        lines = task_description.split('\n')
        requirements = []

        for line in lines:
            line = line.strip()
            if line and not line.startswith(('#', '-', '*')):
                requirements.append(line)

        return ' '.join(requirements[:3])

    def _detect_domain(self, requirements: str) -> str:
        """Detect the architectural domain from requirements.

        Args:
            requirements: Requirements text

        Returns:
            Detected domain
        """
        requirements_lower = requirements.lower()

        domain_keywords = {
            'frontend': ['frontend', 'ui', 'react', 'component', 'interface'],
            'backend': ['backend', 'api', 'server', 'endpoint', 'service'],
            'database': ['database', 'schema', 'migration', 'sql', 'query'],
            'security': ['auth', 'security', 'permission', 'encryption'],
            'infrastructure': ['deploy', 'docker', 'kubernetes', 'infrastructure'],
        }

        for domain, keywords in domain_keywords.items():
            if any(keyword in requirements_lower for keyword in keywords):
                return domain

        return 'general'

    def format_context_for_prompt(
        self, context: dict[str, list[DocumentChunk]]
    ) -> str:
        """Format retrieved context for inclusion in prompt.

        Args:
            context: Retrieved architectural context

        Returns:
            Formatted context string
        """
        sections = []

        if context.get('adrs'):
            sections.append('## Relevant Architecture Decisions\n')
            for i, adr in enumerate(context['adrs'][:3], 1):
                title = adr.metadata.get('title', 'Unknown')
                status = adr.metadata.get('status', 'unknown')
                sections.append(f"{i}. **{title}** (Status: {status})")
                sections.append(f"   {adr.content[:200]}...\n")

        if context.get('patterns'):
            sections.append('\n## Applicable Design Patterns\n')
            for i, pattern in enumerate(context['patterns'], 1):
                name = pattern.metadata.get('name', 'Unknown')
                pattern_type = pattern.metadata.get('pattern_type', 'unknown')
                sections.append(f"{i}. **{name}** ({pattern_type})")
                sections.append(f"   {pattern.content[:150]}...\n")

        if context.get('past_plans'):
            sections.append('\n## Similar Past Plans\n')
            for i, plan in enumerate(context['past_plans'], 1):
                title = plan.metadata.get('title', 'Unknown')
                task_type = plan.metadata.get('task_type', 'general')
                sections.append(f"{i}. **{title}** (Type: {task_type})")
                sections.append(f"   {plan.content[:150]}...\n")

        if context.get('external_knowledge'):
            sections.append('\n## Relevant Best Practices\n')
            for i, kb in enumerate(context['external_knowledge'][:2], 1):
                title = kb.metadata.get('title', 'Unknown')
                sections.append(f"{i}. **{title}**")
                sections.append(f"   {kb.content[:150]}...\n")

        return '\n'.join(sections)

    async def enrich_planning_prompt(self, original_prompt: str, task_description: str) -> str:
        """Enrich planning prompt with RAG context.

        Args:
            original_prompt: Original planning prompt
            task_description: Task description

        Returns:
            Enriched prompt with architectural context
        """
        try:
            context = await self.retrieve_architectural_context(task_description)
            formatted_context = self.format_context_for_prompt(context)

            if formatted_context:
                enriched_prompt = f"""{original_prompt}

---

# Architectural Context

The following architectural decisions, design patterns, and best practices are relevant to this task:

{formatted_context}

Please consider these in your planning and reference them where appropriate.

---

"""
                logger.info('Enriched planning prompt with RAG context')
                return enriched_prompt
            else:
                logger.debug('No relevant context found, using original prompt')
                return original_prompt

        except Exception as e:
            logger.error(f'Failed to enrich planning prompt: {e}')
            return original_prompt

    async def suggest_architectural_decisions(
        self, task_description: str
    ) -> list[dict[str, str]]:
        """Suggest architectural decisions based on past ADRs and patterns.

        Args:
            task_description: Task description

        Returns:
            List of suggested decisions
        """
        context = await self.retrieve_architectural_context(task_description)

        suggestions = []

        for adr in context.get('adrs', [])[:2]:
            suggestions.append(
                {
                    'type': 'adr',
                    'title': adr.metadata.get('title', 'Unknown'),
                    'rationale': adr.content[:300],
                    'status': adr.metadata.get('status', 'unknown'),
                }
            )

        for pattern in context.get('patterns', [])[:2]:
            suggestions.append(
                {
                    'type': 'pattern',
                    'title': f"{pattern.metadata.get('pattern_type', 'Design')} Pattern: {pattern.metadata.get('name', 'Unknown')}",
                    'rationale': pattern.content[:300],
                }
            )

        return suggestions
