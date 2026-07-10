"""External knowledge base loader for best practices and framework docs."""

import asyncio
from pathlib import Path
from typing import Any

import yaml

from openhands.core.logger import openhands_logger as logger
from openhands.rag.indexing_pipeline import IndexingPipeline, MarkdownChunkingStrategy
from openhands.rag.vector_store import DocumentChunk, VectorStore


class ExternalKBLoader:
    """Loads external knowledge base content from curated sources."""

    def __init__(self, vector_store: VectorStore):
        """Initialize external KB loader.

        Args:
            vector_store: Vector store for indexing
        """
        self.vector_store = vector_store
        self.pipeline = IndexingPipeline(MarkdownChunkingStrategy())

    async def load_from_config(self, config_path: str | Path) -> dict[str, Any]:
        """Load knowledge base entries from a configuration file.

        Args:
            config_path: Path to YAML configuration file

        Returns:
            Dictionary with loading statistics
        """
        config_path = Path(config_path)

        if not config_path.exists():
            logger.warning(f'Config file not found: {config_path}')
            return {'indexed': 0, 'failed': 0}

        with open(config_path) as f:
            config = yaml.safe_load(f)

        entries = config.get('knowledge_base', [])
        logger.info(f'Found {len(entries)} knowledge base entries in config')

        stats = {'indexed': 0, 'failed': 0}

        for entry in entries:
            try:
                await self.load_entry(entry)
                stats['indexed'] += 1
            except Exception as e:
                logger.error(f"Failed to load entry '{entry.get('title', 'unknown')}': {e}")
                stats['failed'] += 1

        logger.info(
            f"External KB loading complete: {stats['indexed']} indexed, {stats['failed']} failed"
        )
        return stats

    async def load_entry(self, entry: dict[str, Any]) -> list[str]:
        """Load a single knowledge base entry.

        Args:
            entry: Entry configuration dictionary

        Returns:
            List of document IDs
        """
        title = entry.get('title', 'Untitled')
        category = entry.get('category', 'general')
        content = entry.get('content', '')
        source = entry.get('source', 'curated')
        tags = entry.get('tags', [])

        metadata = {
            'collection': 'external_kb',
            'title': title,
            'category': category,
            'source': source,
            'tags': tags,
            'type': 'external_knowledge',
        }

        chunks = await self.pipeline.process_document(
            content=content, metadata=metadata, document_type='markdown'
        )

        doc_ids = await self.vector_store.index_documents(chunks)

        logger.info(f"Indexed external KB entry '{title}' with {len(chunks)} chunks")
        return doc_ids

    async def load_best_practices(self) -> dict[str, Any]:
        """Load curated best practices.

        Returns:
            Dictionary with loading statistics
        """
        best_practices = [
            {
                'title': 'Twelve-Factor App Methodology',
                'category': 'architecture',
                'tags': ['architecture', 'cloud', 'best-practices'],
                'content': """# The Twelve-Factor App

The twelve-factor app is a methodology for building software-as-a-service applications:

1. **Codebase**: One codebase tracked in version control, many deploys
2. **Dependencies**: Explicitly declare and isolate dependencies
3. **Config**: Store config in the environment
4. **Backing services**: Treat backing services as attached resources
5. **Build, release, run**: Strictly separate build and run stages
6. **Processes**: Execute the app as one or more stateless processes
7. **Port binding**: Export services via port binding
8. **Concurrency**: Scale out via the process model
9. **Disposability**: Maximize robustness with fast startup and graceful shutdown
10. **Dev/prod parity**: Keep development, staging, and production as similar as possible
11. **Logs**: Treat logs as event streams
12. **Admin processes**: Run admin/management tasks as one-off processes

These principles ensure applications are portable, resilient, and scalable.""",
            },
            {
                'title': 'SOLID Principles',
                'category': 'design',
                'tags': ['design', 'oop', 'principles'],
                'content': """# SOLID Design Principles

Five fundamental principles for object-oriented design:

1. **Single Responsibility Principle (SRP)**: A class should have only one reason to change
2. **Open/Closed Principle (OCP)**: Software entities should be open for extension, but closed for modification
3. **Liskov Substitution Principle (LSP)**: Objects should be replaceable with instances of their subtypes
4. **Interface Segregation Principle (ISP)**: Many client-specific interfaces are better than one general-purpose interface
5. **Dependency Inversion Principle (DIP)**: Depend upon abstractions, not concretions

These principles lead to more maintainable, flexible, and testable code.""",
            },
            {
                'title': 'RESTful API Design Best Practices',
                'category': 'api',
                'tags': ['api', 'rest', 'http'],
                'content': """# RESTful API Design Best Practices

Guidelines for designing clean, consistent RESTful APIs:

## Resource Naming
- Use nouns, not verbs: `/users` not `/getUsers`
- Use plural nouns: `/users` not `/user`
- Use hierarchical structure: `/users/{id}/posts`

## HTTP Methods
- GET: Retrieve resources
- POST: Create resources
- PUT: Update entire resource
- PATCH: Partial update
- DELETE: Remove resource

## Status Codes
- 200 OK: Success
- 201 Created: Resource created
- 204 No Content: Success with no response body
- 400 Bad Request: Invalid request
- 401 Unauthorized: Authentication required
- 403 Forbidden: Insufficient permissions
- 404 Not Found: Resource doesn't exist
- 500 Internal Server Error: Server error

## Versioning
- Include version in URL: `/api/v1/users`
- Or use Accept header: `Accept: application/vnd.api+json; version=1`

## Pagination
- Use `limit` and `offset` or `page` and `per_page`
- Return metadata: total count, next/prev links""",
            },
        ]

        stats = {'indexed': 0, 'failed': 0}

        for practice in best_practices:
            try:
                await self.load_entry(practice)
                stats['indexed'] += 1
            except Exception as e:
                logger.error(f"Failed to load best practice '{practice['title']}': {e}")
                stats['failed'] += 1

        return stats

    async def load_security_guidelines(self) -> dict[str, Any]:
        """Load security best practices and guidelines.

        Returns:
            Dictionary with loading statistics
        """
        security_content = [
            {
                'title': 'OWASP Top 10 Security Risks',
                'category': 'security',
                'tags': ['security', 'owasp', 'vulnerabilities'],
                'content': """# OWASP Top 10 Security Risks

The most critical web application security risks:

1. **Broken Access Control**: Unauthorized access to resources
2. **Cryptographic Failures**: Weak encryption or exposed sensitive data
3. **Injection**: SQL, NoSQL, OS command, or LDAP injection
4. **Insecure Design**: Missing or ineffective security controls
5. **Security Misconfiguration**: Insecure default configurations
6. **Vulnerable Components**: Using outdated or vulnerable dependencies
7. **Authentication Failures**: Weak authentication and session management
8. **Data Integrity Failures**: Insecure CI/CD pipelines or untrusted data
9. **Logging Failures**: Insufficient logging and monitoring
10. **Server-Side Request Forgery (SSRF)**: Forcing server to make malicious requests

**Prevention**: Implement defense in depth, validate all inputs, use secure defaults, keep dependencies updated.""",
            },
            {
                'title': 'Secure Coding Practices',
                'category': 'security',
                'tags': ['security', 'coding', 'best-practices'],
                'content': """# Secure Coding Practices

Essential practices for writing secure code:

## Input Validation
- Validate all user inputs
- Use allowlists over denylists
- Sanitize data before processing
- Implement proper type checking

## Authentication & Authorization
- Use multi-factor authentication
- Implement proper session management
- Apply principle of least privilege
- Use secure password hashing (bcrypt, Argon2)

## Data Protection
- Encrypt sensitive data at rest and in transit
- Use HTTPS/TLS for all communications
- Implement proper key management
- Avoid storing sensitive data unnecessarily

## Error Handling
- Don't expose sensitive information in errors
- Log security events properly
- Implement proper exception handling
- Use generic error messages for users

## Dependencies
- Keep dependencies updated
- Use dependency scanning tools
- Verify package integrity
- Remove unused dependencies""",
            },
        ]

        stats = {'indexed': 0, 'failed': 0}

        for content in security_content:
            try:
                await self.load_entry(content)
                stats['indexed'] += 1
            except Exception as e:
                logger.error(f"Failed to load security guideline '{content['title']}': {e}")
                stats['failed'] += 1

        return stats

    async def load_default_knowledge_base(self) -> dict[str, Any]:
        """Load default curated knowledge base.

        Returns:
            Combined statistics from all sources
        """
        logger.info('Loading default knowledge base...')

        results = await asyncio.gather(
            self.load_best_practices(), self.load_security_guidelines(), return_exceptions=True
        )

        total_indexed = 0
        total_failed = 0

        for result in results:
            if isinstance(result, dict):
                total_indexed += result.get('indexed', 0)
                total_failed += result.get('failed', 0)
            elif isinstance(result, Exception):
                logger.error(f'Failed to load knowledge base section: {result}')
                total_failed += 1

        logger.info(
            f'Default knowledge base loaded: {total_indexed} indexed, {total_failed} failed'
        )
        return {'indexed': total_indexed, 'failed': total_failed}
