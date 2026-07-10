"""RAG (Retrieval-Augmented Generation) infrastructure for OpenHands.

This module provides vector-based knowledge retrieval for architectural decisions,
design patterns, and task planning support.
"""

from openhands.rag.vector_store import DocumentChunk, VectorStore

__all__ = ['DocumentChunk', 'VectorStore']
