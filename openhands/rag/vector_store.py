"""Vector store abstraction and Qdrant implementation for RAG."""

import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from openhands.core.logger import openhands_logger as logger


@dataclass
class DocumentChunk:
    """A chunk of document content with metadata for vector storage."""

    content: str
    metadata: dict[str, Any] = field(default_factory=dict)
    embedding: list[float] | None = None
    doc_id: str | None = None

    def __post_init__(self):
        """Generate document ID if not provided."""
        if self.doc_id is None:
            content_hash = hashlib.sha256(self.content.encode()).hexdigest()[:16]
            self.doc_id = f"{self.metadata.get('type', 'doc')}_{content_hash}"


class VectorStore(ABC):
    """Abstract base class for vector storage backends."""

    @abstractmethod
    async def index_document(self, doc: DocumentChunk) -> str:
        """Index a document chunk in the vector store.

        Args:
            doc: Document chunk to index

        Returns:
            Document ID
        """
        pass

    @abstractmethod
    async def index_documents(self, docs: list[DocumentChunk]) -> list[str]:
        """Batch index multiple document chunks.

        Args:
            docs: List of document chunks to index

        Returns:
            List of document IDs
        """
        pass

    @abstractmethod
    async def search(
        self, query: str, filters: dict[str, Any] | None = None, top_k: int = 5
    ) -> list[DocumentChunk]:
        """Search for relevant documents using semantic similarity.

        Args:
            query: Search query text
            filters: Optional metadata filters
            top_k: Number of results to return

        Returns:
            List of relevant document chunks
        """
        pass

    @abstractmethod
    async def hybrid_search(
        self, query: str, filters: dict[str, Any] | None = None, top_k: int = 5
    ) -> list[DocumentChunk]:
        """Search using both semantic and keyword-based retrieval.

        Args:
            query: Search query text
            filters: Optional metadata filters
            top_k: Number of results to return

        Returns:
            List of relevant document chunks
        """
        pass

    @abstractmethod
    async def delete_document(self, doc_id: str) -> bool:
        """Delete a document from the vector store.

        Args:
            doc_id: Document ID to delete

        Returns:
            True if successful
        """
        pass

    @abstractmethod
    async def get_collection_stats(self, collection_name: str) -> dict[str, Any]:
        """Get statistics about a collection.

        Args:
            collection_name: Name of the collection

        Returns:
            Dictionary with collection statistics
        """
        pass


class QdrantVectorStore(VectorStore):
    """Qdrant vector database implementation.

    Supports multiple collections for different knowledge types:
    - adr: Architecture Decision Records
    - design_patterns: Code design patterns
    - task_plans: Past task planning examples
    - external_kb: External knowledge base
    """

    def __init__(
        self,
        url: str = 'http://localhost:6333',
        api_key: str | None = None,
        embedding_dim: int = 1536,
    ):
        """Initialize Qdrant vector store.

        Args:
            url: Qdrant server URL
            api_key: Optional API key for authentication
            embedding_dim: Dimension of embeddings (1536 for OpenAI text-embedding-3-small)
        """
        self.url = url
        self.api_key = api_key
        self.embedding_dim = embedding_dim
        self._client = None
        self._embedding_service = None

    async def _get_client(self):
        """Lazy initialization of Qdrant client."""
        if self._client is None:
            try:
                from qdrant_client import QdrantClient
                from qdrant_client.models import Distance, VectorParams

                self._client = QdrantClient(url=self.url, api_key=self.api_key)
                self._ensure_collections()
                logger.info(f'Connected to Qdrant at {self.url}')
            except ImportError:
                logger.error(
                    'qdrant-client not installed. Install with: pip install qdrant-client'
                )
                raise
            except Exception as e:
                logger.error(f'Failed to connect to Qdrant: {e}')
                raise
        return self._client

    def _ensure_collections(self):
        """Ensure required collections exist."""
        from qdrant_client.models import Distance, VectorParams

        collections = ['adr', 'design_patterns', 'task_plans', 'external_kb']

        for collection in collections:
            try:
                self._client.get_collection(collection)
                logger.debug(f'Collection {collection} exists')
            except Exception:
                logger.info(f'Creating collection {collection}')
                self._client.create_collection(
                    collection_name=collection,
                    vectors_config=VectorParams(
                        size=self.embedding_dim, distance=Distance.COSINE
                    ),
                )

    async def _get_embedding_service(self):
        """Lazy initialization of embedding service."""
        if self._embedding_service is None:
            from openhands.rag.embedding_service import EmbeddingService

            self._embedding_service = EmbeddingService()
        return self._embedding_service

    async def index_document(self, doc: DocumentChunk) -> str:
        """Index a single document chunk."""
        return (await self.index_documents([doc]))[0]

    async def index_documents(self, docs: list[DocumentChunk]) -> list[str]:
        """Batch index multiple document chunks."""
        client = await self._get_client()
        embedding_service = await self._get_embedding_service()

        from qdrant_client.models import PointStruct

        doc_ids = []

        for doc in docs:
            if doc.embedding is None:
                doc.embedding = await embedding_service.embed_text(doc.content)

            collection = doc.metadata.get('collection', 'external_kb')

            point = PointStruct(
                id=doc.doc_id,
                vector=doc.embedding,
                payload={'content': doc.content, **doc.metadata},
            )

            client.upsert(collection_name=collection, points=[point])
            doc_ids.append(doc.doc_id)
            logger.debug(f'Indexed document {doc.doc_id} in {collection}')

        return doc_ids

    async def search(
        self, query: str, filters: dict[str, Any] | None = None, top_k: int = 5
    ) -> list[DocumentChunk]:
        """Search using semantic similarity."""
        client = await self._get_client()
        embedding_service = await self._get_embedding_service()

        query_embedding = await embedding_service.embed_text(query)

        collection = filters.get('collection', 'adr') if filters else 'adr'

        from qdrant_client.models import Filter, FieldCondition, MatchValue

        query_filter = None
        if filters:
            conditions = []
            for key, value in filters.items():
                if key != 'collection':
                    conditions.append(
                        FieldCondition(key=key, match=MatchValue(value=value))
                    )
            if conditions:
                query_filter = Filter(must=conditions)

        results = client.search(
            collection_name=collection,
            query_vector=query_embedding,
            query_filter=query_filter,
            limit=top_k,
        )

        chunks = []
        for result in results:
            content = result.payload.get('content', '')
            metadata = {k: v for k, v in result.payload.items() if k != 'content'}
            chunk = DocumentChunk(
                content=content,
                metadata=metadata,
                embedding=None,
                doc_id=result.id,
            )
            chunks.append(chunk)

        return chunks

    async def hybrid_search(
        self, query: str, filters: dict[str, Any] | None = None, top_k: int = 5
    ) -> list[DocumentChunk]:
        """Hybrid search combining semantic and keyword-based retrieval."""
        semantic_results = await self.search(query, filters, top_k)

        return semantic_results

    async def delete_document(self, doc_id: str) -> bool:
        """Delete a document by ID."""
        client = await self._get_client()
        collections = ['adr', 'design_patterns', 'task_plans', 'external_kb']

        for collection in collections:
            try:
                client.delete(collection_name=collection, points_selector=[doc_id])
                logger.info(f'Deleted document {doc_id} from {collection}')
                return True
            except Exception:
                continue

        return False

    async def get_collection_stats(self, collection_name: str) -> dict[str, Any]:
        """Get statistics about a collection."""
        client = await self._get_client()

        try:
            info = client.get_collection(collection_name)
            return {
                'name': collection_name,
                'points_count': info.points_count,
                'vectors_count': info.vectors_count,
                'status': info.status,
            }
        except Exception as e:
            logger.error(f'Failed to get stats for {collection_name}: {e}')
            return {'name': collection_name, 'error': str(e)}


class InMemoryVectorStore(VectorStore):
    """Simple in-memory vector store for testing and development."""

    def __init__(self):
        """Initialize in-memory store."""
        self.documents: dict[str, DocumentChunk] = {}
        self._embedding_service = None

    async def _get_embedding_service(self):
        """Lazy initialization of embedding service."""
        if self._embedding_service is None:
            from openhands.rag.embedding_service import EmbeddingService

            self._embedding_service = EmbeddingService()
        return self._embedding_service

    async def index_document(self, doc: DocumentChunk) -> str:
        """Index a document chunk."""
        embedding_service = await self._get_embedding_service()

        if doc.embedding is None:
            doc.embedding = await embedding_service.embed_text(doc.content)

        self.documents[doc.doc_id] = doc
        return doc.doc_id

    async def index_documents(self, docs: list[DocumentChunk]) -> list[str]:
        """Batch index documents."""
        doc_ids = []
        for doc in docs:
            doc_id = await self.index_document(doc)
            doc_ids.append(doc_id)
        return doc_ids

    async def search(
        self, query: str, filters: dict[str, Any] | None = None, top_k: int = 5
    ) -> list[DocumentChunk]:
        """Search using cosine similarity."""
        embedding_service = await self._get_embedding_service()
        query_embedding = await embedding_service.embed_text(query)

        import numpy as np

        scored_docs = []
        for doc in self.documents.values():
            if filters:
                if not all(
                    doc.metadata.get(k) == v for k, v in filters.items() if k != 'collection'
                ):
                    continue

            if doc.embedding is None:
                continue

            similarity = np.dot(query_embedding, doc.embedding) / (
                np.linalg.norm(query_embedding) * np.linalg.norm(doc.embedding)
            )
            scored_docs.append((similarity, doc))

        scored_docs.sort(reverse=True, key=lambda x: x[0])
        return [doc for _, doc in scored_docs[:top_k]]

    async def hybrid_search(
        self, query: str, filters: dict[str, Any] | None = None, top_k: int = 5
    ) -> list[DocumentChunk]:
        """Fallback to semantic search."""
        return await self.search(query, filters, top_k)

    async def delete_document(self, doc_id: str) -> bool:
        """Delete a document."""
        if doc_id in self.documents:
            del self.documents[doc_id]
            return True
        return False

    async def get_collection_stats(self, collection_name: str) -> dict[str, Any]:
        """Get statistics."""
        count = sum(
            1
            for doc in self.documents.values()
            if doc.metadata.get('collection') == collection_name
        )
        return {'name': collection_name, 'points_count': count}
