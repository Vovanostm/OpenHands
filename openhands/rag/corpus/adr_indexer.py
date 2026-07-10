"""ADR (Architecture Decision Record) indexer with MADR format support."""

import os
from datetime import datetime
from pathlib import Path
from typing import Any

import frontmatter

from openhands.core.logger import openhands_logger as logger
from openhands.rag.indexing_pipeline import IndexingPipeline, MarkdownChunkingStrategy
from openhands.rag.vector_store import DocumentChunk, VectorStore


class ADRIndexer:
    """Indexes Architecture Decision Records in MADR format.

    Supports both structured MADR format with YAML frontmatter and plain Markdown ADRs.
    """

    def __init__(
        self,
        vector_store: VectorStore,
        adr_directory: str | Path = 'docs/architecture/decisions',
    ):
        """Initialize ADR indexer.

        Args:
            vector_store: Vector store for indexing
            adr_directory: Path to ADR directory
        """
        self.vector_store = vector_store
        self.adr_directory = Path(adr_directory)
        self.pipeline = IndexingPipeline(MarkdownChunkingStrategy())

    async def index_directory(self) -> dict[str, Any]:
        """Index all ADRs in the configured directory.

        Returns:
            Dictionary with indexing statistics
        """
        if not self.adr_directory.exists():
            logger.warning(f'ADR directory not found: {self.adr_directory}')
            return {'indexed': 0, 'failed': 0, 'skipped': 0}

        adr_files = list(self.adr_directory.glob('*.md'))
        logger.info(f'Found {len(adr_files)} ADR files in {self.adr_directory}')

        stats = {'indexed': 0, 'failed': 0, 'skipped': 0}

        for adr_file in adr_files:
            try:
                await self.index_adr(adr_file)
                stats['indexed'] += 1
            except Exception as e:
                logger.error(f'Failed to index {adr_file}: {e}')
                stats['failed'] += 1

        logger.info(f"ADR indexing complete: {stats['indexed']} indexed, {stats['failed']} failed")
        return stats

    async def index_adr(self, adr_path: str | Path) -> list[str]:
        """Index a single ADR file.

        Args:
            adr_path: Path to ADR file

        Returns:
            List of document IDs
        """
        adr_path = Path(adr_path)

        with open(adr_path, encoding='utf-8') as f:
            content = f.read()

        parsed = frontmatter.loads(content)

        metadata = self._extract_adr_metadata(parsed.metadata, adr_path)
        adr_content = parsed.content

        metadata['collection'] = 'adr'
        metadata['source_file'] = str(adr_path)

        chunks = await self.pipeline.process_document(
            content=adr_content, metadata=metadata, document_type='markdown'
        )

        doc_ids = await self.vector_store.index_documents(chunks)

        logger.info(f"Indexed ADR '{metadata.get('title')}' with {len(chunks)} chunks")
        return doc_ids

    def _extract_adr_metadata(
        self, frontmatter_data: dict[str, Any], adr_path: Path
    ) -> dict[str, Any]:
        """Extract and normalize metadata from ADR frontmatter.

        Args:
            frontmatter_data: Frontmatter data from the ADR
            adr_path: Path to the ADR file

        Returns:
            Normalized metadata dictionary
        """
        metadata: dict[str, Any] = {}

        metadata['status'] = frontmatter_data.get('status', 'proposed')

        if 'decision_date' in frontmatter_data:
            date_value = frontmatter_data['decision_date']
            if isinstance(date_value, datetime):
                metadata['decision_date'] = date_value.isoformat()
            else:
                metadata['decision_date'] = str(date_value)
        else:
            metadata['decision_date'] = self._get_file_date(adr_path)

        metadata['domain'] = frontmatter_data.get('domain', 'general')

        metadata['tags'] = frontmatter_data.get('tags', [])
        if isinstance(metadata['tags'], str):
            metadata['tags'] = [tag.strip() for tag in metadata['tags'].split(',')]

        metadata['alternatives'] = frontmatter_data.get('alternatives', [])

        metadata['consequences'] = frontmatter_data.get('consequences', {})

        metadata['title'] = frontmatter_data.get(
            'title', self._extract_title_from_filename(adr_path)
        )

        metadata['adr_number'] = self._extract_adr_number(adr_path)

        if 'supersedes' in frontmatter_data:
            metadata['supersedes'] = frontmatter_data['supersedes']

        if 'superseded_by' in frontmatter_data:
            metadata['superseded_by'] = frontmatter_data['superseded_by']

        return metadata

    def _get_file_date(self, path: Path) -> str:
        """Get file modification date.

        Args:
            path: Path to file

        Returns:
            ISO format date string
        """
        try:
            stat = os.stat(path)
            mtime = datetime.fromtimestamp(stat.st_mtime)
            return mtime.date().isoformat()
        except Exception:
            return datetime.now().date().isoformat()

    def _extract_title_from_filename(self, path: Path) -> str:
        """Extract title from ADR filename.

        Args:
            path: Path to ADR file

        Returns:
            Extracted title
        """
        filename = path.stem

        parts = filename.split('-', 1)
        if len(parts) > 1:
            title = parts[1].replace('-', ' ').replace('_', ' ').title()
            return title

        return filename.replace('-', ' ').replace('_', ' ').title()

    def _extract_adr_number(self, path: Path) -> int | None:
        """Extract ADR number from filename.

        Args:
            path: Path to ADR file

        Returns:
            ADR number or None
        """
        filename = path.stem

        import re

        match = re.match(r'^(\d+)', filename)
        if match:
            return int(match.group(1))

        match = re.search(r'adr-(\d+)', filename.lower())
        if match:
            return int(match.group(1))

        return None

    async def get_adr_by_number(self, adr_number: int) -> list[DocumentChunk]:
        """Retrieve an ADR by its number.

        Args:
            adr_number: ADR number

        Returns:
            List of document chunks for the ADR
        """
        results = await self.vector_store.search(
            query=f'ADR {adr_number}', filters={'adr_number': adr_number}, top_k=10
        )
        return results

    async def get_adrs_by_domain(self, domain: str, top_k: int = 5) -> list[DocumentChunk]:
        """Retrieve ADRs in a specific domain.

        Args:
            domain: Domain name
            top_k: Number of results

        Returns:
            List of document chunks
        """
        results = await self.vector_store.search(
            query=f'{domain} architecture decisions', filters={'domain': domain}, top_k=top_k
        )
        return results

    async def get_active_adrs(self, top_k: int = 10) -> list[DocumentChunk]:
        """Retrieve all active (accepted) ADRs.

        Args:
            top_k: Number of results

        Returns:
            List of document chunks
        """
        results = await self.vector_store.search(
            query='active architecture decisions', filters={'status': 'accepted'}, top_k=top_k
        )
        return results
