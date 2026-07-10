"""RAG Manager for managing vector store and indexing operations."""

import asyncio
from pathlib import Path
from typing import Any

from openhands.core.config.rag_config import RAGConfig
from openhands.core.logger import openhands_logger as logger
from openhands.rag.corpus.adr_indexer import ADRIndexer
from openhands.rag.corpus.code_pattern_extractor import CodePatternExtractor
from openhands.rag.corpus.external_kb_loader import ExternalKBLoader
from openhands.rag.corpus.task_plan_indexer import TaskPlanIndexer
from openhands.rag.embedding_service import EmbeddingService
from openhands.rag.vector_store import InMemoryVectorStore, QdrantVectorStore, VectorStore


class RAGManager:
    """Manager for RAG operations including indexing, search, and statistics."""

    def __init__(self, config: RAGConfig | None = None):
        """Initialize RAG manager.

        Args:
            config: RAG configuration (uses defaults if not provided)
        """
        self.config = config or RAGConfig()
        self._vector_store: VectorStore | None = None
        self._embedding_service: EmbeddingService | None = None

    def get_vector_store(self) -> VectorStore:
        """Get or create vector store instance.

        Returns:
            Vector store instance
        """
        if self._vector_store is None:
            if self.config.use_in_memory_store:
                logger.info('Using in-memory vector store')
                self._vector_store = InMemoryVectorStore()
            else:
                logger.info(f'Connecting to Qdrant at {self.config.qdrant_url}')
                self._vector_store = QdrantVectorStore(
                    url=self.config.qdrant_url,
                    api_key=self.config.qdrant_api_key,
                )
        return self._vector_store

    def get_embedding_service(self) -> EmbeddingService:
        """Get or create embedding service instance.

        Returns:
            Embedding service instance
        """
        if self._embedding_service is None:
            self._embedding_service = EmbeddingService(
                provider=self.config.embedding_provider,
                model=self.config.embedding_model,
                api_key=self.config.embedding_api_key,
            )
        return self._embedding_service

    async def index_adrs(
        self, adr_directory: str | Path | None = None
    ) -> dict[str, Any]:
        """Index Architecture Decision Records.

        Args:
            adr_directory: Path to ADR directory (uses config default if not provided)

        Returns:
            Indexing statistics
        """
        adr_dir = Path(adr_directory) if adr_directory else Path(self.config.adr_directory)

        logger.info(f'Indexing ADRs from {adr_dir}')

        indexer = ADRIndexer(vector_store=self.get_vector_store(), adr_directory=adr_dir)
        stats = await indexer.index_directory()

        logger.info(f"ADR indexing complete: {stats}")
        return stats

    async def index_codebase(
        self, directory: str | Path, extensions: list[str] | None = None
    ) -> dict[str, Any]:
        """Extract and index code patterns from a directory.

        Args:
            directory: Root directory to scan
            extensions: File extensions to process (default: ['.py'])

        Returns:
            Extraction statistics
        """
        logger.info(f'Extracting code patterns from {directory}')

        extractor = CodePatternExtractor(vector_store=self.get_vector_store())
        stats = await extractor.extract_from_directory(directory, extensions)

        logger.info(f"Code pattern extraction complete: {stats}")
        return stats

    async def index_task_plans(self, directory: str | Path) -> dict[str, Any]:
        """Index past task plans.

        Args:
            directory: Directory containing PLAN.md files

        Returns:
            Indexing statistics
        """
        logger.info(f'Indexing task plans from {directory}')

        indexer = TaskPlanIndexer(vector_store=self.get_vector_store())
        stats = await indexer.index_plan_directory(directory)

        logger.info(f"Task plan indexing complete: {stats}")
        return stats

    async def load_external_knowledge(
        self, config_path: str | Path | None = None
    ) -> dict[str, Any]:
        """Load external knowledge base.

        Args:
            config_path: Path to knowledge base config file (loads defaults if not provided)

        Returns:
            Loading statistics
        """
        loader = ExternalKBLoader(vector_store=self.get_vector_store())

        if config_path:
            logger.info(f'Loading external knowledge from {config_path}')
            stats = await loader.load_from_config(config_path)
        else:
            logger.info('Loading default knowledge base')
            stats = await loader.load_default_knowledge_base()

        logger.info(f"External KB loading complete: {stats}")
        return stats

    async def search(
        self, query: str, collection: str | None = None, top_k: int = 5
    ) -> list[dict[str, Any]]:
        """Search the vector store.

        Args:
            query: Search query
            collection: Optional collection filter
            top_k: Number of results

        Returns:
            List of search results
        """
        filters = {'collection': collection} if collection else {}

        results = await self.get_vector_store().search(query=query, filters=filters, top_k=top_k)

        formatted_results = []
        for result in results:
            formatted_results.append(
                {
                    'content': result.content[:200] + '...' if len(result.content) > 200 else result.content,
                    'metadata': result.metadata,
                    'doc_id': result.doc_id,
                }
            )

        return formatted_results

    async def get_stats(self) -> dict[str, Any]:
        """Get statistics about indexed content.

        Returns:
            Statistics dictionary
        """
        vector_store = self.get_vector_store()

        collections = ['adr', 'design_patterns', 'task_plans', 'external_kb']
        stats = {}

        for collection in collections:
            try:
                collection_stats = await vector_store.get_collection_stats(collection)
                stats[collection] = collection_stats
            except Exception as e:
                logger.error(f'Failed to get stats for {collection}: {e}')
                stats[collection] = {'error': str(e)}

        return stats

    async def index_all(
        self,
        adr_directory: str | Path | None = None,
        code_directory: str | Path | None = None,
        plans_directory: str | Path | None = None,
    ) -> dict[str, Any]:
        """Index all knowledge sources.

        Args:
            adr_directory: Path to ADR directory
            code_directory: Path to codebase root
            plans_directory: Path to plans directory

        Returns:
            Combined statistics
        """
        logger.info('Starting full indexing of all knowledge sources')

        results = {}

        if adr_directory or self.config.adr_directory:
            results['adrs'] = await self.index_adrs(adr_directory)

        if code_directory:
            results['code_patterns'] = await self.index_codebase(code_directory)

        if plans_directory:
            results['task_plans'] = await self.index_task_plans(plans_directory)

        if self.config.index_external_kb:
            results['external_kb'] = await self.load_external_knowledge()

        logger.info('Full indexing complete')
        return results
