"""Tests for indexing pipeline and chunking strategies."""

import pytest

from openhands.rag.indexing_pipeline import (
    ChunkingStrategy,
    CodeChunkingStrategy,
    IndexingPipeline,
    MarkdownChunkingStrategy,
)


@pytest.fixture
def chunking_strategy():
    """Create a basic chunking strategy."""
    return ChunkingStrategy(chunk_size=100, chunk_overlap=20)


@pytest.fixture
def markdown_strategy():
    """Create a markdown chunking strategy."""
    return MarkdownChunkingStrategy(chunk_size=150, chunk_overlap=30)


@pytest.fixture
def code_strategy():
    """Create a code chunking strategy."""
    return CodeChunkingStrategy(chunk_size=200, chunk_overlap=40)


def test_basic_text_chunking(chunking_strategy):
    """Test basic text chunking."""
    text = 'A' * 250
    chunks = chunking_strategy.chunk_text(text)

    assert len(chunks) > 1
    assert all(len(chunk.content) <= 120 for chunk in chunks)
    assert chunks[0].metadata['chunk_num'] == 0


def test_short_text_no_chunking(chunking_strategy):
    """Test that short text is not chunked."""
    text = 'This is a short text.'
    chunks = chunking_strategy.chunk_text(text)

    assert len(chunks) == 1
    assert chunks[0].content == text


def test_chunking_with_metadata(chunking_strategy):
    """Test that metadata is preserved in chunks."""
    text = 'A' * 250
    metadata = {'type': 'test', 'author': 'tester'}
    chunks = chunking_strategy.chunk_text(text, metadata)

    assert all(chunk.metadata['type'] == 'test' for chunk in chunks)
    assert all(chunk.metadata['author'] == 'tester' for chunk in chunks)


def test_markdown_section_preservation(markdown_strategy):
    """Test that markdown sections are preserved."""
    markdown = """# Main Title

This is the introduction section.

## Subsection 1

Content for subsection 1.

## Subsection 2

Content for subsection 2.
"""
    chunks = markdown_strategy.chunk_text(markdown)

    assert len(chunks) >= 1
    assert any('Main Title' in chunk.content for chunk in chunks)


def test_code_boundary_detection(code_strategy):
    """Test code boundary detection."""
    code = """
def function_one():
    pass

def function_two():
    pass

class MyClass:
    pass
"""
    chunks = code_strategy.chunk_text(code)

    assert len(chunks) >= 1


@pytest.mark.asyncio
async def test_indexing_pipeline_text_document():
    """Test processing a text document through the pipeline."""
    pipeline = IndexingPipeline()
    content = 'This is a test document about software architecture.'
    metadata = {'title': 'Test Doc', 'type': 'text'}

    chunks = await pipeline.process_document(content, metadata, document_type='text')

    assert len(chunks) >= 1
    assert all('title' in chunk.metadata for chunk in chunks)


@pytest.mark.asyncio
async def test_indexing_pipeline_markdown_document():
    """Test processing a markdown document."""
    pipeline = IndexingPipeline()
    content = """# Test Document

## Section 1

Content here.
"""
    metadata = {'title': 'Markdown Doc'}

    chunks = await pipeline.process_document(content, metadata, document_type='markdown')

    assert len(chunks) >= 1
    assert chunks[0].metadata['document_type'] == 'markdown'


@pytest.mark.asyncio
async def test_indexing_pipeline_metadata_extraction():
    """Test automatic metadata extraction."""
    pipeline = IndexingPipeline()
    content = 'A' * 500
    metadata = {'type': 'doc'}

    chunks = await pipeline.process_document(content, metadata)

    assert 'word_count' in chunks[0].metadata
    assert 'char_count' in chunks[0].metadata
    assert chunks[0].metadata['char_count'] == 500
