"""Tests for vector store implementations."""

import pytest

from openhands.rag.vector_store import DocumentChunk, InMemoryVectorStore


@pytest.fixture
def in_memory_store():
    """Create an in-memory vector store for testing."""
    return InMemoryVectorStore()


@pytest.fixture
def sample_chunks():
    """Create sample document chunks for testing."""
    return [
        DocumentChunk(
            content='This is a document about Python programming and software design.',
            metadata={'type': 'doc', 'topic': 'programming'},
        ),
        DocumentChunk(
            content='Architecture Decision Record for using PostgreSQL database.',
            metadata={'type': 'adr', 'status': 'accepted', 'domain': 'backend'},
        ),
        DocumentChunk(
            content='Design pattern: Singleton ensures a class has only one instance.',
            metadata={
                'type': 'design_pattern',
                'pattern_type': 'singleton',
                'name': 'SingletonPattern',
            },
        ),
    ]


@pytest.mark.asyncio
async def test_index_single_document(in_memory_store, sample_chunks):
    """Test indexing a single document."""
    chunk = sample_chunks[0]
    doc_id = await in_memory_store.index_document(chunk)

    assert doc_id is not None
    assert doc_id == chunk.doc_id
    assert doc_id in in_memory_store.documents


@pytest.mark.asyncio
async def test_index_multiple_documents(in_memory_store, sample_chunks):
    """Test batch indexing of documents."""
    doc_ids = await in_memory_store.index_documents(sample_chunks)

    assert len(doc_ids) == len(sample_chunks)
    assert all(doc_id in in_memory_store.documents for doc_id in doc_ids)


@pytest.mark.asyncio
async def test_search_semantic_similarity(in_memory_store, sample_chunks):
    """Test semantic similarity search."""
    await in_memory_store.index_documents(sample_chunks)

    results = await in_memory_store.search(query='database architecture', top_k=2)

    assert len(results) <= 2
    assert any('PostgreSQL' in result.content for result in results)


@pytest.mark.asyncio
async def test_search_with_filters(in_memory_store, sample_chunks):
    """Test search with metadata filters."""
    await in_memory_store.index_documents(sample_chunks)

    results = await in_memory_store.search(
        query='architecture', filters={'type': 'adr'}, top_k=5
    )

    assert all(result.metadata.get('type') == 'adr' for result in results)


@pytest.mark.asyncio
async def test_delete_document(in_memory_store, sample_chunks):
    """Test document deletion."""
    doc_ids = await in_memory_store.index_documents(sample_chunks)
    first_doc_id = doc_ids[0]

    deleted = await in_memory_store.delete_document(first_doc_id)

    assert deleted is True
    assert first_doc_id not in in_memory_store.documents


@pytest.mark.asyncio
async def test_get_collection_stats(in_memory_store, sample_chunks):
    """Test collection statistics."""
    await in_memory_store.index_documents(sample_chunks)

    stats = await in_memory_store.get_collection_stats('test_collection')

    assert 'name' in stats
    assert 'points_count' in stats


@pytest.mark.asyncio
async def test_empty_search_returns_empty_list(in_memory_store):
    """Test that search on empty store returns empty list."""
    results = await in_memory_store.search(query='anything', top_k=5)

    assert results == []


@pytest.mark.asyncio
async def test_document_chunk_auto_id_generation():
    """Test automatic document ID generation."""
    chunk = DocumentChunk(content='Test content', metadata={'type': 'test'})

    assert chunk.doc_id is not None
    assert isinstance(chunk.doc_id, str)
    assert len(chunk.doc_id) > 0
