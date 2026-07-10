"""Indexing pipeline for chunking and processing documents."""

import re
from typing import Any

from openhands.core.logger import openhands_logger as logger
from openhands.rag.vector_store import DocumentChunk


class ChunkingStrategy:
    """Base class for document chunking strategies."""

    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        """Initialize chunking strategy.

        Args:
            chunk_size: Target size for each chunk in characters
            chunk_overlap: Number of characters to overlap between chunks
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_text(self, text: str, metadata: dict[str, Any] | None = None) -> list[DocumentChunk]:
        """Chunk text into smaller pieces with overlap.

        Args:
            text: Text to chunk
            metadata: Metadata to attach to each chunk

        Returns:
            List of document chunks
        """
        if not text or len(text) <= self.chunk_size:
            return [DocumentChunk(content=text, metadata=metadata or {})]

        chunks = []
        start = 0
        chunk_num = 0

        while start < len(text):
            end = min(start + self.chunk_size, len(text))

            if end < len(text):
                end = self._find_sentence_boundary(text, end)

            chunk_text = text[start:end].strip()

            if chunk_text:
                chunk_metadata = {**(metadata or {}), 'chunk_num': chunk_num}
                chunks.append(DocumentChunk(content=chunk_text, metadata=chunk_metadata))
                chunk_num += 1

            start = end - self.chunk_overlap

        logger.debug(f'Chunked text into {len(chunks)} chunks')
        return chunks

    def _find_sentence_boundary(self, text: str, position: int) -> int:
        """Find the nearest sentence boundary after the position.

        Args:
            text: Full text
            position: Target position

        Returns:
            Position of sentence boundary
        """
        sentence_endings = ['.', '!', '?', '\n\n']
        search_window = 100

        search_end = min(position + search_window, len(text))
        search_text = text[position:search_end]

        best_pos = position
        best_score = float('inf')

        for ending in sentence_endings:
            pos = search_text.find(ending)
            if pos != -1:
                abs_pos = position + pos + len(ending)
                distance = abs(abs_pos - position)
                if distance < best_score:
                    best_score = distance
                    best_pos = abs_pos

        return min(best_pos, len(text))


class MarkdownChunkingStrategy(ChunkingStrategy):
    """Chunking strategy that preserves Markdown structure."""

    def chunk_text(self, text: str, metadata: dict[str, Any] | None = None) -> list[DocumentChunk]:
        """Chunk Markdown text preserving section structure.

        Args:
            text: Markdown text to chunk
            metadata: Metadata to attach to each chunk

        Returns:
            List of document chunks
        """
        sections = self._split_by_headers(text)

        chunks = []
        current_chunk = ''
        current_headers = []

        for section_type, content in sections:
            if section_type == 'header':
                if current_chunk and len(current_chunk) > self.chunk_size:
                    chunk_metadata = {
                        **(metadata or {}),
                        'headers': current_headers.copy(),
                        'chunk_num': len(chunks),
                    }
                    chunks.append(
                        DocumentChunk(content=current_chunk.strip(), metadata=chunk_metadata)
                    )
                    current_chunk = ''

                current_headers = self._extract_headers(content)
                current_chunk += content + '\n\n'
            else:
                if len(current_chunk) + len(content) > self.chunk_size and current_chunk:
                    chunk_metadata = {
                        **(metadata or {}),
                        'headers': current_headers.copy(),
                        'chunk_num': len(chunks),
                    }
                    chunks.append(
                        DocumentChunk(content=current_chunk.strip(), metadata=chunk_metadata)
                    )
                    current_chunk = self._get_overlap_text(current_chunk)

                current_chunk += content + '\n\n'

        if current_chunk.strip():
            chunk_metadata = {
                **(metadata or {}),
                'headers': current_headers.copy(),
                'chunk_num': len(chunks),
            }
            chunks.append(DocumentChunk(content=current_chunk.strip(), metadata=chunk_metadata))

        logger.debug(f'Chunked Markdown into {len(chunks)} chunks')
        return chunks

    def _split_by_headers(self, text: str) -> list[tuple[str, str]]:
        """Split text by Markdown headers.

        Args:
            text: Markdown text

        Returns:
            List of (section_type, content) tuples
        """
        header_pattern = re.compile(r'^(#{1,6}\s+.+)$', re.MULTILINE)
        sections = []
        last_end = 0

        for match in header_pattern.finditer(text):
            if match.start() > last_end:
                sections.append(('content', text[last_end : match.start()]))
            sections.append(('header', match.group(0)))
            last_end = match.end()

        if last_end < len(text):
            sections.append(('content', text[last_end:]))

        return sections

    def _extract_headers(self, header_line: str) -> list[str]:
        """Extract header hierarchy from a header line.

        Args:
            header_line: Markdown header line

        Returns:
            List of headers in hierarchy
        """
        match = re.match(r'^(#{1,6})\s+(.+)$', header_line)
        if match:
            level = len(match.group(1))
            title = match.group(2).strip()
            return [f'h{level}: {title}']
        return []

    def _get_overlap_text(self, text: str) -> str:
        """Get overlap text from the end of a chunk.

        Args:
            text: Full chunk text

        Returns:
            Overlap text
        """
        if len(text) <= self.chunk_overlap:
            return text
        return text[-self.chunk_overlap :]


class CodeChunkingStrategy(ChunkingStrategy):
    """Chunking strategy for source code that preserves function/class boundaries."""

    def chunk_text(self, text: str, metadata: dict[str, Any] | None = None) -> list[DocumentChunk]:
        """Chunk code text preserving logical boundaries.

        Args:
            text: Code text to chunk
            metadata: Metadata to attach to each chunk

        Returns:
            List of document chunks
        """
        lines = text.split('\n')
        chunks = []
        current_chunk = []
        current_size = 0

        for line in lines:
            line_size = len(line) + 1

            is_boundary = self._is_code_boundary(line)

            if current_size + line_size > self.chunk_size and current_chunk and is_boundary:
                chunk_text = '\n'.join(current_chunk)
                chunk_metadata = {**(metadata or {}), 'chunk_num': len(chunks)}
                chunks.append(DocumentChunk(content=chunk_text, metadata=chunk_metadata))

                overlap_lines = self._get_overlap_lines(current_chunk)
                current_chunk = overlap_lines
                current_size = sum(len(l) + 1 for l in current_chunk)

            current_chunk.append(line)
            current_size += line_size

        if current_chunk:
            chunk_text = '\n'.join(current_chunk)
            chunk_metadata = {**(metadata or {}), 'chunk_num': len(chunks)}
            chunks.append(DocumentChunk(content=chunk_text, metadata=chunk_metadata))

        logger.debug(f'Chunked code into {len(chunks)} chunks')
        return chunks

    def _is_code_boundary(self, line: str) -> bool:
        """Check if a line is a logical code boundary.

        Args:
            line: Code line

        Returns:
            True if this is a good boundary point
        """
        stripped = line.strip()

        if not stripped:
            return True

        boundary_patterns = [
            r'^def\s+',
            r'^class\s+',
            r'^async\s+def\s+',
            r'^@',
            r'^#\s*---',
            r'^/\*',
            r'^\*/',
        ]

        for pattern in boundary_patterns:
            if re.match(pattern, stripped):
                return True

        return False

    def _get_overlap_lines(self, lines: list[str]) -> list[str]:
        """Get overlap lines from the end of a chunk.

        Args:
            lines: All lines in current chunk

        Returns:
            Lines to include in overlap
        """
        overlap_size = 0
        overlap_lines = []

        for line in reversed(lines):
            line_size = len(line) + 1
            if overlap_size + line_size > self.chunk_overlap:
                break
            overlap_lines.insert(0, line)
            overlap_size += line_size

        return overlap_lines


class IndexingPipeline:
    """Pipeline for processing and indexing documents."""

    def __init__(self, chunking_strategy: ChunkingStrategy | None = None):
        """Initialize indexing pipeline.

        Args:
            chunking_strategy: Strategy for chunking documents
        """
        self.chunking_strategy = chunking_strategy or ChunkingStrategy()

    async def process_document(
        self,
        content: str,
        metadata: dict[str, Any],
        document_type: str = 'text',
    ) -> list[DocumentChunk]:
        """Process a document through the indexing pipeline.

        Args:
            content: Document content
            metadata: Document metadata
            document_type: Type of document (text, markdown, code)

        Returns:
            List of document chunks ready for indexing
        """
        metadata = self._extract_metadata(content, metadata, document_type)

        if document_type == 'markdown' or metadata.get('format') == 'markdown':
            strategy = MarkdownChunkingStrategy(
                self.chunking_strategy.chunk_size,
                self.chunking_strategy.chunk_overlap,
            )
        elif document_type == 'code' or metadata.get('format') == 'code':
            strategy = CodeChunkingStrategy(
                self.chunking_strategy.chunk_size,
                self.chunking_strategy.chunk_overlap,
            )
        else:
            strategy = self.chunking_strategy

        chunks = strategy.chunk_text(content, metadata)

        logger.info(f"Processed document '{metadata.get('title', 'unknown')}' into {len(chunks)} chunks")
        return chunks

    def _extract_metadata(
        self, content: str, metadata: dict[str, Any], document_type: str
    ) -> dict[str, Any]:
        """Extract additional metadata from document content.

        Args:
            content: Document content
            metadata: Existing metadata
            document_type: Type of document

        Returns:
            Enhanced metadata
        """
        enhanced = metadata.copy()

        if 'title' not in enhanced:
            enhanced['title'] = self._extract_title(content, document_type)

        if 'word_count' not in enhanced:
            enhanced['word_count'] = len(content.split())

        if 'char_count' not in enhanced:
            enhanced['char_count'] = len(content)

        enhanced['document_type'] = document_type

        return enhanced

    def _extract_title(self, content: str, document_type: str) -> str:
        """Extract title from document content.

        Args:
            content: Document content
            document_type: Type of document

        Returns:
            Extracted title or default
        """
        if document_type == 'markdown':
            match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
            if match:
                return match.group(1).strip()

        lines = content.split('\n', 1)
        if lines:
            return lines[0][:100].strip()

        return 'Untitled'
