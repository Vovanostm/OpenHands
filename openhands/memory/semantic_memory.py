"""Semantic memory with vector-based microagent retrieval."""

import asyncio
from typing import Callable

from openhands.core.logger import openhands_logger as logger
from openhands.events.observation.agent import MicroagentKnowledge
from openhands.events.stream import EventStream
from openhands.memory.memory import Memory
from openhands.rag.vector_store import VectorStore


class SemanticMemory(Memory):
    """Enhanced Memory with vector-based microagent retrieval.

    This class extends the base Memory to add semantic search capabilities
    for microagent knowledge retrieval, while maintaining backward compatibility
    with keyword-based matching.
    """

    def __init__(
        self,
        event_stream: EventStream,
        sid: str,
        vector_store: VectorStore | None = None,
        status_callback: Callable | None = None,
        semantic_threshold: float = 0.7,
        enable_semantic_search: bool = True,
    ):
        """Initialize semantic memory.

        Args:
            event_stream: Event stream for communication
            sid: Session ID
            vector_store: Vector store for semantic search (optional)
            status_callback: Status callback function
            semantic_threshold: Minimum similarity score for semantic matches
            enable_semantic_search: Enable semantic search (falls back to keyword if False)
        """
        super().__init__(event_stream, sid, status_callback)
        self.vector_store = vector_store
        self.semantic_threshold = semantic_threshold
        self.enable_semantic_search = enable_semantic_search
        self._microagents_indexed = False

    async def _index_microagents(self):
        """Index all loaded microagents in the vector store."""
        if self._microagents_indexed or not self.vector_store:
            return

        from openhands.rag.vector_store import DocumentChunk

        chunks = []

        for name, microagent in self.knowledge_microagents.items():
            metadata = {
                'collection': 'external_kb',
                'type': 'microagent',
                'microagent_name': name,
                'triggers': microagent.triggers if hasattr(microagent, 'triggers') else [],
            }

            chunk = DocumentChunk(
                content=f"# Microagent: {name}\n\nTriggers: {', '.join(microagent.triggers if hasattr(microagent, 'triggers') else [])}\n\n{microagent.content}",
                metadata=metadata,
            )
            chunks.append(chunk)

        if chunks:
            try:
                await self.vector_store.index_documents(chunks)
                self._microagents_indexed = True
                logger.info(f'Indexed {len(chunks)} microagents in vector store')
            except Exception as e:
                logger.error(f'Failed to index microagents: {e}')

    def _find_microagent_knowledge(self, query: str) -> list[MicroagentKnowledge]:
        """Find microagent knowledge using semantic search with keyword fallback.

        Args:
            query: Search query

        Returns:
            List of matched microagent knowledge
        """
        if (
            self.vector_store
            and self.enable_semantic_search
            and not self._microagents_indexed
        ):
            asyncio.run(self._index_microagents())

        if self.vector_store and self.enable_semantic_search:
            try:
                semantic_matches = asyncio.run(self._semantic_search_microagents(query))
                keyword_matches = self._keyword_match_microagents(query)

                merged = self._merge_microagent_results(keyword_matches, semantic_matches)
                return merged
            except Exception as e:
                logger.warning(f'Semantic search failed, falling back to keyword matching: {e}')
                return self._keyword_match_microagents(query)
        else:
            return self._keyword_match_microagents(query)

    def _keyword_match_microagents(self, query: str) -> list[MicroagentKnowledge]:
        """Original keyword-based microagent matching.

        Args:
            query: Search query

        Returns:
            List of matched microagent knowledge
        """
        recalled_content: list[MicroagentKnowledge] = []

        if not query:
            return recalled_content

        for name, microagent in self.knowledge_microagents.items():
            trigger = microagent.match_trigger(query)
            if trigger:
                logger.info("Microagent '%s' triggered by keyword '%s'", name, trigger)
                recalled_content.append(
                    MicroagentKnowledge(
                        name=microagent.name,
                        trigger=trigger,
                        content=microagent.content,
                    )
                )
        return recalled_content

    async def _semantic_search_microagents(self, query: str) -> list[MicroagentKnowledge]:
        """Search for relevant microagents using semantic similarity.

        Args:
            query: Search query

        Returns:
            List of semantically matched microagent knowledge
        """
        if not self.vector_store or not query:
            return []

        try:
            results = await self.vector_store.search(
                query=query, filters={'type': 'microagent'}, top_k=3
            )

            recalled_content: list[MicroagentKnowledge] = []

            for result in results:
                microagent_name = result.metadata.get('microagent_name')
                if microagent_name and microagent_name in self.knowledge_microagents:
                    microagent = self.knowledge_microagents[microagent_name]
                    logger.info(
                        "Microagent '%s' matched semantically for query '%s'",
                        microagent_name,
                        query[:50],
                    )
                    recalled_content.append(
                        MicroagentKnowledge(
                            name=microagent.name,
                            trigger='semantic_match',
                            content=microagent.content,
                        )
                    )

            return recalled_content

        except Exception as e:
            logger.error(f'Error in semantic microagent search: {e}')
            return []

    def _merge_microagent_results(
        self,
        keyword_matches: list[MicroagentKnowledge],
        semantic_matches: list[MicroagentKnowledge],
    ) -> list[MicroagentKnowledge]:
        """Merge and deduplicate keyword and semantic matches.

        Args:
            keyword_matches: Matches from keyword search
            semantic_matches: Matches from semantic search

        Returns:
            Merged and deduplicated list
        """
        seen_names = set()
        merged = []

        for match in keyword_matches:
            if match.name not in seen_names:
                merged.append(match)
                seen_names.add(match.name)

        for match in semantic_matches:
            if match.name not in seen_names:
                merged.append(match)
                seen_names.add(match.name)

        return merged
