"""Tests for RAG agents."""

import pytest

from openhands.agenthub.rag_agents.extractor_agent import ExtractorAgent
from openhands.agenthub.rag_agents.orchestrator_agent import (
    QueryComplexity,
    RAGOrchestratorAgent,
)
from openhands.agenthub.rag_agents.planner_agent import RAGPlannerAgent
from openhands.agenthub.rag_agents.qa_agent import QAAgent
from openhands.rag.vector_store import DocumentChunk, InMemoryVectorStore


@pytest.fixture
def vector_store():
    """Create a vector store for testing."""
    return InMemoryVectorStore()


@pytest.fixture
async def populated_vector_store(vector_store):
    """Create and populate a vector store with sample data."""
    chunks = [
        DocumentChunk(
            content="""# ADR: Use PostgreSQL for Database
Status: accepted
Domain: backend

We decided to use PostgreSQL as our primary database.
Must ensure proper indexing for performance.
Should implement connection pooling.
""",
            metadata={
                'collection': 'adr',
                'type': 'adr',
                'status': 'accepted',
                'domain': 'backend',
                'title': 'Use PostgreSQL',
            },
        ),
        DocumentChunk(
            content="""# Singleton Pattern

Ensures a class has only one instance.
Must implement thread-safe instantiation.
""",
            metadata={
                'collection': 'design_patterns',
                'type': 'design_pattern',
                'pattern_type': 'singleton',
                'name': 'SingletonPattern',
            },
        ),
    ]
    await vector_store.index_documents(chunks)
    return vector_store


@pytest.fixture
def planner_agent(vector_store):
    """Create a planner agent."""
    return RAGPlannerAgent(vector_store)


@pytest.fixture
def extractor_agent():
    """Create an extractor agent."""
    return ExtractorAgent()


@pytest.fixture
def qa_agent(vector_store):
    """Create a QA agent."""
    return QAAgent(vector_store)


def test_planner_detect_domain():
    """Test domain detection from requirements."""
    planner = RAGPlannerAgent(InMemoryVectorStore())

    assert planner._detect_domain('Create a React component') == 'frontend'
    assert planner._detect_domain('Build an API endpoint') == 'backend'
    assert planner._detect_domain('Add database migration') == 'database'
    assert planner._detect_domain('Implement authentication') == 'security'


def test_extractor_extract_from_adr():
    """Test constraint extraction from ADR."""
    extractor = ExtractorAgent()

    adr_chunk = DocumentChunk(
        content="""# ADR: API Authentication

Status: accepted

We must implement JWT-based authentication.
Should use refresh tokens for security.
Must not store tokens in localStorage.
""",
        metadata={'type': 'adr', 'collection': 'adr'},
    )

    constraints = extractor._extract_from_adr(adr_chunk)

    assert len(constraints['must_have']) > 0
    assert len(constraints['should_have']) > 0
    assert len(constraints['must_not']) > 0


def test_qa_parse_architectural_decisions():
    """Test parsing architectural decisions from plan."""
    qa = QAAgent()

    plan = """# Implementation Plan

We will use React for the frontend.
**Decision**: Implement REST API with FastAPI.
Decision: Use PostgreSQL for data storage.
"""

    decisions = qa._parse_architectural_decisions(plan)

    assert len(decisions) > 0
    assert any('React' in d['text'] or 'REST' in d['text'] for d in decisions)


def test_qa_validate_security():
    """Test security validation."""
    qa = QAAgent()

    plan_with_api = 'Create API endpoints for user data.'
    decisions = []

    issues = qa._validate_security(plan_with_api, decisions)

    assert len(issues) > 0
    assert any('authentication' in issue.lower() for issue in issues)


def test_qa_assess_performance():
    """Test performance assessment."""
    qa = QAAgent()

    plan_with_queries = 'Fetch all users from database and display them.'
    decisions = []

    warnings = qa._assess_performance(plan_with_queries, decisions)

    assert len(warnings) > 0
    assert any('pagination' in warning.lower() or 'cache' in warning.lower() for warning in warnings)


def test_orchestrator_assess_complexity():
    """Test query complexity assessment."""
    planner = RAGPlannerAgent(InMemoryVectorStore())
    extractor = ExtractorAgent()
    qa = QAAgent()
    orchestrator = RAGOrchestratorAgent(planner, extractor, qa)

    simple_query = 'Add a button'
    moderate_query = 'Implement user authentication with JWT tokens'
    complex_query = """Refactor the entire database layer to support multiple databases,
    integrate caching, and migrate existing data while maintaining backward compatibility.
    This involves multiple services and requires careful planning."""

    assert orchestrator._assess_complexity(simple_query) == QueryComplexity.SIMPLE
    assert orchestrator._assess_complexity(moderate_query) == QueryComplexity.MODERATE
    assert orchestrator._assess_complexity(complex_query) == QueryComplexity.COMPLEX


@pytest.mark.asyncio
async def test_planner_retrieve_context(populated_vector_store):
    """Test retrieving architectural context."""
    planner = RAGPlannerAgent(populated_vector_store)

    context = await planner.retrieve_architectural_context('database architecture')

    assert 'adrs' in context
    assert 'patterns' in context


@pytest.mark.asyncio
async def test_extractor_extract_constraints(extractor_agent):
    """Test constraint extraction from multiple documents."""
    documents = [
        DocumentChunk(
            content='Must implement proper error handling. Should use logging.',
            metadata={'type': 'adr'},
        ),
        DocumentChunk(
            content='Must not use deprecated APIs. Should follow SOLID principles.',
            metadata={'type': 'adr'},
        ),
    ]

    constraints = await extractor_agent.extract_constraints(documents, 'API design')

    assert len(constraints['must_have']) > 0
    assert len(constraints['should_have']) > 0
    assert len(constraints['must_not']) > 0


@pytest.mark.asyncio
async def test_qa_validate_plan(qa_agent):
    """Test full plan validation."""
    plan = """# API Implementation Plan

We will create REST endpoints for user management.
Using JWT tokens for authentication.
"""

    results = await qa_agent.validate_plan(plan)

    assert 'conflicts' in results
    assert 'security_issues' in results
    assert 'performance_warnings' in results
    assert 'recommendations' in results
