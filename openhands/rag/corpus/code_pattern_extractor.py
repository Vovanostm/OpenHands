"""Code pattern extraction using AST analysis."""

import ast
import re
from pathlib import Path
from typing import Any

from openhands.core.logger import openhands_logger as logger
from openhands.rag.indexing_pipeline import CodeChunkingStrategy, IndexingPipeline
from openhands.rag.vector_store import DocumentChunk, VectorStore


class DesignPattern:
    """Represents a detected design pattern in code."""

    def __init__(
        self,
        pattern_type: str,
        name: str,
        code: str,
        file_path: str,
        line_number: int,
        description: str = '',
    ):
        """Initialize design pattern.

        Args:
            pattern_type: Type of pattern (singleton, factory, decorator, etc.)
            name: Name of the pattern instance
            code: Code snippet
            file_path: Source file path
            line_number: Starting line number
            description: Optional description
        """
        self.pattern_type = pattern_type
        self.name = name
        self.code = code
        self.file_path = file_path
        self.line_number = line_number
        self.description = description


class CodePatternExtractor:
    """Extracts design patterns from code using AST analysis."""

    def __init__(self, vector_store: VectorStore):
        """Initialize code pattern extractor.

        Args:
            vector_store: Vector store for indexing
        """
        self.vector_store = vector_store
        self.pipeline = IndexingPipeline(CodeChunkingStrategy())

    async def extract_from_directory(
        self, directory: str | Path, extensions: list[str] | None = None
    ) -> dict[str, Any]:
        """Extract design patterns from all Python files in a directory.

        Args:
            directory: Directory to scan
            extensions: File extensions to process (default: ['.py'])

        Returns:
            Dictionary with extraction statistics
        """
        directory = Path(directory)
        extensions = extensions or ['.py']

        if not directory.exists():
            logger.warning(f'Directory not found: {directory}')
            return {'indexed': 0, 'failed': 0, 'patterns': {}}

        files = []
        for ext in extensions:
            files.extend(directory.rglob(f'*{ext}'))

        logger.info(f'Found {len(files)} code files in {directory}')

        stats = {'indexed': 0, 'failed': 0, 'patterns': {}}

        for file_path in files:
            try:
                patterns = await self.extract_from_file(file_path)
                for pattern in patterns:
                    pattern_type = pattern.pattern_type
                    stats['patterns'][pattern_type] = stats['patterns'].get(pattern_type, 0) + 1
                stats['indexed'] += 1
            except Exception as e:
                logger.error(f'Failed to extract patterns from {file_path}: {e}')
                stats['failed'] += 1

        logger.info(
            f"Pattern extraction complete: {stats['indexed']} files, {sum(stats['patterns'].values())} patterns"
        )
        return stats

    async def extract_from_file(self, file_path: str | Path) -> list[DesignPattern]:
        """Extract design patterns from a single Python file.

        Args:
            file_path: Path to Python file

        Returns:
            List of detected patterns
        """
        file_path = Path(file_path)

        with open(file_path, encoding='utf-8') as f:
            code = f.read()

        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            logger.warning(f'Syntax error in {file_path}: {e}')
            return []

        patterns = []

        patterns.extend(self._detect_singleton(tree, code, str(file_path)))
        patterns.extend(self._detect_factory(tree, code, str(file_path)))
        patterns.extend(self._detect_decorator(tree, code, str(file_path)))
        patterns.extend(self._detect_repository(tree, code, str(file_path)))
        patterns.extend(self._detect_builder(tree, code, str(file_path)))

        if patterns:
            await self._index_patterns(patterns)

        return patterns

    def _detect_singleton(self, tree: ast.AST, code: str, file_path: str) -> list[DesignPattern]:
        """Detect Singleton pattern.

        Args:
            tree: AST tree
            code: Source code
            file_path: File path

        Returns:
            List of detected singleton patterns
        """
        patterns = []

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                has_instance_attr = False
                has_new_method = False

                for item in node.body:
                    if isinstance(item, ast.Assign):
                        for target in item.targets:
                            if isinstance(target, ast.Name) and target.id == '_instance':
                                has_instance_attr = True

                    if isinstance(item, ast.FunctionDef) and item.name == '__new__':
                        has_new_method = True

                if has_instance_attr and has_new_method:
                    pattern_code = ast.get_source_segment(code, node)
                    if pattern_code:
                        patterns.append(
                            DesignPattern(
                                pattern_type='singleton',
                                name=node.name,
                                code=pattern_code,
                                file_path=file_path,
                                line_number=node.lineno,
                                description=f'Singleton class {node.name}',
                            )
                        )

        return patterns

    def _detect_factory(self, tree: ast.AST, code: str, file_path: str) -> list[DesignPattern]:
        """Detect Factory pattern.

        Args:
            tree: AST tree
            code: Source code
            file_path: File path

        Returns:
            List of detected factory patterns
        """
        patterns = []

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if 'create' in node.name.lower() or 'factory' in node.name.lower():
                    pattern_code = ast.get_source_segment(code, node)
                    if pattern_code and self._has_object_creation(node):
                        patterns.append(
                            DesignPattern(
                                pattern_type='factory',
                                name=node.name,
                                code=pattern_code,
                                file_path=file_path,
                                line_number=node.lineno,
                                description=f'Factory function {node.name}',
                            )
                        )

        return patterns

    def _detect_decorator(self, tree: ast.AST, code: str, file_path: str) -> list[DesignPattern]:
        """Detect Decorator pattern.

        Args:
            tree: AST tree
            code: Source code
            file_path: File path

        Returns:
            List of detected decorator patterns
        """
        patterns = []

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                if 'decorator' in node.name.lower() or 'wrapper' in node.name.lower():
                    pattern_code = ast.get_source_segment(code, node)
                    if pattern_code:
                        patterns.append(
                            DesignPattern(
                                pattern_type='decorator',
                                name=node.name,
                                code=pattern_code,
                                file_path=file_path,
                                line_number=node.lineno,
                                description=f'Decorator class {node.name}',
                            )
                        )

        return patterns

    def _detect_repository(self, tree: ast.AST, code: str, file_path: str) -> list[DesignPattern]:
        """Detect Repository pattern.

        Args:
            tree: AST tree
            code: Source code
            file_path: File path

        Returns:
            List of detected repository patterns
        """
        patterns = []

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                if 'repository' in node.name.lower() or 'repo' in node.name.lower():
                    has_crud_methods = self._has_crud_methods(node)
                    if has_crud_methods:
                        pattern_code = ast.get_source_segment(code, node)
                        if pattern_code:
                            patterns.append(
                                DesignPattern(
                                    pattern_type='repository',
                                    name=node.name,
                                    code=pattern_code,
                                    file_path=file_path,
                                    line_number=node.lineno,
                                    description=f'Repository class {node.name}',
                                )
                            )

        return patterns

    def _detect_builder(self, tree: ast.AST, code: str, file_path: str) -> list[DesignPattern]:
        """Detect Builder pattern.

        Args:
            tree: AST tree
            code: Source code
            file_path: File path

        Returns:
            List of detected builder patterns
        """
        patterns = []

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                if 'builder' in node.name.lower():
                    has_build_method = any(
                        isinstance(item, ast.FunctionDef) and item.name == 'build'
                        for item in node.body
                    )
                    if has_build_method:
                        pattern_code = ast.get_source_segment(code, node)
                        if pattern_code:
                            patterns.append(
                                DesignPattern(
                                    pattern_type='builder',
                                    name=node.name,
                                    code=pattern_code,
                                    file_path=file_path,
                                    line_number=node.lineno,
                                    description=f'Builder class {node.name}',
                                )
                            )

        return patterns

    def _has_object_creation(self, node: ast.FunctionDef) -> bool:
        """Check if function creates objects.

        Args:
            node: Function node

        Returns:
            True if function creates objects
        """
        for child in ast.walk(node):
            if isinstance(child, ast.Call):
                if isinstance(child.func, ast.Name):
                    if child.func.id[0].isupper():
                        return True
        return False

    def _has_crud_methods(self, node: ast.ClassDef) -> bool:
        """Check if class has CRUD methods.

        Args:
            node: Class node

        Returns:
            True if class has CRUD methods
        """
        crud_keywords = ['create', 'get', 'find', 'update', 'delete', 'save']
        method_names = [
            item.name for item in node.body if isinstance(item, ast.FunctionDef)
        ]

        matches = sum(1 for keyword in crud_keywords if any(keyword in m for m in method_names))
        return matches >= 2

    async def _index_patterns(self, patterns: list[DesignPattern]) -> list[str]:
        """Index detected patterns in vector store.

        Args:
            patterns: List of detected patterns

        Returns:
            List of document IDs
        """
        chunks = []

        for pattern in patterns:
            metadata = {
                'collection': 'design_patterns',
                'pattern_type': pattern.pattern_type,
                'name': pattern.name,
                'file_path': pattern.file_path,
                'line_number': pattern.line_number,
                'type': 'design_pattern',
            }

            content = f"""# {pattern.pattern_type.title()} Pattern: {pattern.name}

{pattern.description}

**File**: {pattern.file_path}
**Line**: {pattern.line_number}

```python
{pattern.code}
```
"""

            chunk = DocumentChunk(content=content, metadata=metadata)
            chunks.append(chunk)

        if chunks:
            doc_ids = await self.vector_store.index_documents(chunks)
            logger.info(f'Indexed {len(patterns)} design patterns')
            return doc_ids

        return []
