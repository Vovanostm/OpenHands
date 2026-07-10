"""Task plan indexer for learning from past planning sessions."""

import re
from datetime import datetime
from pathlib import Path
from typing import Any

from openhands.core.logger import openhands_logger as logger
from openhands.rag.indexing_pipeline import IndexingPipeline, MarkdownChunkingStrategy
from openhands.rag.vector_store import DocumentChunk, VectorStore


class TaskPlanIndexer:
    """Indexes past task plans (PLAN.md files) for learning decomposition strategies."""

    def __init__(self, vector_store: VectorStore):
        """Initialize task plan indexer.

        Args:
            vector_store: Vector store for indexing
        """
        self.vector_store = vector_store
        self.pipeline = IndexingPipeline(MarkdownChunkingStrategy())

    async def index_plan_directory(self, directory: str | Path) -> dict[str, Any]:
        """Index all PLAN.md files in a directory tree.

        Args:
            directory: Root directory to scan

        Returns:
            Dictionary with indexing statistics
        """
        directory = Path(directory)

        if not directory.exists():
            logger.warning(f'Plan directory not found: {directory}')
            return {'indexed': 0, 'failed': 0}

        plan_files = list(directory.rglob('PLAN.md')) + list(directory.rglob('plan.md'))
        logger.info(f'Found {len(plan_files)} plan files in {directory}')

        stats = {'indexed': 0, 'failed': 0}

        for plan_file in plan_files:
            try:
                await self.index_plan(plan_file)
                stats['indexed'] += 1
            except Exception as e:
                logger.error(f'Failed to index {plan_file}: {e}')
                stats['failed'] += 1

        logger.info(f"Plan indexing complete: {stats['indexed']} indexed, {stats['failed']} failed")
        return stats

    async def index_plan(
        self, plan_path: str | Path, outcome: str | None = None
    ) -> list[str]:
        """Index a single task plan file.

        Args:
            plan_path: Path to PLAN.md file
            outcome: Optional outcome indicator (success, failure, partial)

        Returns:
            List of document IDs
        """
        plan_path = Path(plan_path)

        with open(plan_path, encoding='utf-8') as f:
            content = f.read()

        metadata = self._extract_plan_metadata(content, plan_path, outcome)
        metadata['collection'] = 'task_plans'

        chunks = await self.pipeline.process_document(
            content=content, metadata=metadata, document_type='markdown'
        )

        doc_ids = await self.vector_store.index_documents(chunks)

        logger.info(f"Indexed plan '{metadata.get('title')}' with {len(chunks)} chunks")
        return doc_ids

    def _extract_plan_metadata(
        self, content: str, plan_path: Path, outcome: str | None
    ) -> dict[str, Any]:
        """Extract metadata from plan content.

        Args:
            content: Plan content
            plan_path: Path to plan file
            outcome: Optional outcome

        Returns:
            Metadata dictionary
        """
        metadata: dict[str, Any] = {}

        title_match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
        if title_match:
            metadata['title'] = title_match.group(1).strip()
        else:
            metadata['title'] = 'Task Plan'

        metadata['task_type'] = self._infer_task_type(content)

        metadata['complexity'] = self._assess_complexity(content)

        metadata['technologies'] = self._extract_technologies(content)

        metadata['domains'] = self._extract_domains(content)

        metadata['source_file'] = str(plan_path)

        metadata['indexed_date'] = datetime.now().isoformat()

        if outcome:
            metadata['outcome'] = outcome

        return metadata

    def _infer_task_type(self, content: str) -> str:
        """Infer the type of task from plan content.

        Args:
            content: Plan content

        Returns:
            Task type
        """
        content_lower = content.lower()

        task_patterns = {
            'feature': ['implement', 'add feature', 'new feature', 'create feature'],
            'bug_fix': ['fix bug', 'bug fix', 'resolve issue', 'patch'],
            'refactoring': ['refactor', 'restructure', 'reorganize', 'cleanup'],
            'architecture': ['architecture', 'design system', 'adr', 'architectural'],
            'integration': ['integrate', 'integration', 'connect', 'api integration'],
            'optimization': ['optimize', 'performance', 'improve speed', 'efficiency'],
            'documentation': ['document', 'documentation', 'readme', 'docs'],
            'testing': ['test', 'testing', 'test suite', 'unit test'],
        }

        for task_type, patterns in task_patterns.items():
            if any(pattern in content_lower for pattern in patterns):
                return task_type

        return 'general'

    def _assess_complexity(self, content: str) -> str:
        """Assess the complexity of the plan.

        Args:
            content: Plan content

        Returns:
            Complexity level (low, medium, high)
        """
        lines = content.split('\n')
        sections = sum(1 for line in lines if line.startswith('#'))
        word_count = len(content.split())

        if sections <= 3 and word_count < 500:
            return 'low'
        elif sections <= 6 and word_count < 1500:
            return 'medium'
        else:
            return 'high'

    def _extract_technologies(self, content: str) -> list[str]:
        """Extract technology mentions from plan content.

        Args:
            content: Plan content

        Returns:
            List of technologies
        """
        tech_patterns = [
            r'\b(Python|JavaScript|TypeScript|Java|Go|Rust|C\+\+)\b',
            r'\b(React|Vue|Angular|Django|Flask|FastAPI|Express)\b',
            r'\b(PostgreSQL|MySQL|MongoDB|Redis|Elasticsearch)\b',
            r'\b(Docker|Kubernetes|AWS|GCP|Azure)\b',
            r'\b(GraphQL|REST|gRPC|WebSocket)\b',
        ]

        technologies = set()
        for pattern in tech_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            technologies.update(match.lower() for match in matches)

        return list(technologies)

    def _extract_domains(self, content: str) -> list[str]:
        """Extract domain areas from plan content.

        Args:
            content: Plan content

        Returns:
            List of domains
        """
        domain_keywords = {
            'frontend': ['frontend', 'ui', 'user interface', 'component', 'react'],
            'backend': ['backend', 'api', 'server', 'database', 'service'],
            'devops': ['deployment', 'ci/cd', 'docker', 'kubernetes', 'infrastructure'],
            'security': ['authentication', 'authorization', 'security', 'encryption'],
            'testing': ['test', 'testing', 'qa', 'quality assurance'],
            'database': ['database', 'schema', 'migration', 'sql', 'query'],
        }

        content_lower = content.lower()
        domains = []

        for domain, keywords in domain_keywords.items():
            if any(keyword in content_lower for keyword in keywords):
                domains.append(domain)

        return domains if domains else ['general']

    async def search_similar_plans(
        self, query: str, task_type: str | None = None, top_k: int = 5
    ) -> list[DocumentChunk]:
        """Search for similar past plans.

        Args:
            query: Search query
            task_type: Optional task type filter
            top_k: Number of results

        Returns:
            List of similar plan chunks
        """
        filters = {'collection': 'task_plans'}
        if task_type:
            filters['task_type'] = task_type

        results = await self.vector_store.search(query=query, filters=filters, top_k=top_k)
        return results
