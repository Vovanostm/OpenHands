"""CLI for RAG management operations."""

import asyncio
import sys
from pathlib import Path

import click

from openhands.core.config.rag_config import RAGConfig
from openhands.core.logger import openhands_logger as logger
from openhands.rag.management.rag_manager import RAGManager


@click.group()
@click.option('--qdrant-url', default='http://localhost:6333', help='Qdrant server URL')
@click.option('--use-in-memory', is_flag=True, help='Use in-memory vector store')
@click.pass_context
def rag(ctx, qdrant_url, use_in_memory):
    """RAG (Retrieval-Augmented Generation) management CLI."""
    ctx.ensure_object(dict)
    config = RAGConfig(
        enabled=True, qdrant_url=qdrant_url, use_in_memory_store=use_in_memory
    )
    ctx.obj['manager'] = RAGManager(config)


@rag.command()
@click.option('--source', type=click.Choice(['adr', 'codebase', 'plans', 'external', 'all']), required=True, help='Source to index')
@click.option('--path', type=click.Path(exists=True), help='Path to source directory')
@click.option('--config', type=click.Path(exists=True), help='Config file for external KB')
@click.pass_context
def index(ctx, source, path, config):
    """Index knowledge sources into vector store."""
    manager: RAGManager = ctx.obj['manager']

    async def run_indexing():
        if source == 'adr':
            if not path:
                click.echo('Error: --path is required for ADR indexing', err=True)
                sys.exit(1)
            stats = await manager.index_adrs(path)
            click.echo(f"Indexed {stats['indexed']} ADRs, {stats['failed']} failed")

        elif source == 'codebase':
            if not path:
                click.echo('Error: --path is required for codebase indexing', err=True)
                sys.exit(1)
            stats = await manager.index_codebase(path)
            click.echo(
                f"Indexed {stats['indexed']} files, found {sum(stats['patterns'].values())} patterns"
            )

        elif source == 'plans':
            if not path:
                click.echo('Error: --path is required for plan indexing', err=True)
                sys.exit(1)
            stats = await manager.index_task_plans(path)
            click.echo(f"Indexed {stats['indexed']} plans, {stats['failed']} failed")

        elif source == 'external':
            if config:
                stats = await manager.load_external_knowledge(config)
            else:
                stats = await manager.load_external_knowledge()
            click.echo(f"Loaded {stats['indexed']} knowledge items, {stats['failed']} failed")

        elif source == 'all':
            click.echo('Indexing all knowledge sources...')
            adr_path = path or 'docs/architecture/decisions'
            results = await manager.index_all(
                adr_directory=adr_path if Path(adr_path).exists() else None,
                code_directory=Path.cwd() / 'openhands',
                plans_directory=Path.cwd() / '.agents_tmp',
            )
            for source_name, stats in results.items():
                click.echo(f"\n{source_name}: {stats}")

    asyncio.run(run_indexing())


@rag.command()
@click.argument('query')
@click.option('--collection', help='Filter by collection (adr, design_patterns, task_plans, external_kb)')
@click.option('--top-k', default=5, help='Number of results')
@click.pass_context
def search(ctx, query, collection, top_k):
    """Search the vector store."""
    manager: RAGManager = ctx.obj['manager']

    async def run_search():
        results = await manager.search(query, collection, top_k)

        if not results:
            click.echo('No results found')
            return

        click.echo(f'\nFound {len(results)} results:\n')
        for i, result in enumerate(results, 1):
            click.echo(f"{i}. {result['metadata'].get('title', 'Unknown')}")
            click.echo(f"   Collection: {result['metadata'].get('collection', 'unknown')}")
            click.echo(f"   Content: {result['content']}")
            click.echo()

    asyncio.run(run_search())


@rag.command()
@click.pass_context
def stats(ctx):
    """Show vector store statistics."""
    manager: RAGManager = ctx.obj['manager']

    async def show_stats():
        stats = await manager.get_stats()

        click.echo('\nVector Store Statistics:\n')
        for collection, info in stats.items():
            click.echo(f"{collection}:")
            if 'error' in info:
                click.echo(f"  Error: {info['error']}")
            else:
                click.echo(f"  Points: {info.get('points_count', 0)}")
                click.echo(f"  Status: {info.get('status', 'unknown')}")
            click.echo()

    asyncio.run(show_stats())


@rag.command()
@click.option('--adr-dir', help='ADR directory', default='docs/architecture/decisions')
@click.option('--code-dir', help='Code directory', default='openhands')
@click.option('--load-external', is_flag=True, help='Load external knowledge base')
@click.pass_context
def init(ctx, adr_dir, code_dir, load_external):
    """Initialize RAG system with default content."""
    manager: RAGManager = ctx.obj['manager']

    async def initialize():
        click.echo('Initializing RAG system...\n')

        results = {}

        if Path(adr_dir).exists():
            click.echo(f'Indexing ADRs from {adr_dir}...')
            results['adrs'] = await manager.index_adrs(adr_dir)

        if Path(code_dir).exists():
            click.echo(f'Extracting code patterns from {code_dir}...')
            results['code_patterns'] = await manager.index_codebase(code_dir)

        if load_external:
            click.echo('Loading external knowledge base...')
            results['external_kb'] = await manager.load_external_knowledge()

        click.echo('\nInitialization complete!')
        for source, stats in results.items():
            click.echo(f"{source}: {stats}")

    asyncio.run(initialize())


if __name__ == '__main__':
    rag()
