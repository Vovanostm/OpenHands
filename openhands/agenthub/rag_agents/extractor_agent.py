"""Extractor agent for extracting architectural constraints from documents."""

import re
from typing import Any

from openhands.core.logger import openhands_logger as logger
from openhands.rag.vector_store import DocumentChunk


class ExtractorAgent:
    """Extracts relevant architectural constraints from retrieved documents.

    Processes ADRs, design patterns, and best practices to identify
    requirements, recommendations, and trade-offs relevant to the current task.
    """

    def __init__(self):
        """Initialize extractor agent."""
        pass

    async def extract_constraints(
        self, documents: list[DocumentChunk], context: str
    ) -> dict[str, list[str]]:
        """Extract architectural constraints from documents.

        Args:
            documents: Retrieved document chunks
            context: Planning context/query

        Returns:
            Dictionary with categorized constraints
        """
        if not documents:
            return {
                'must_have': [],
                'should_have': [],
                'must_not': [],
                'trade_offs': [],
            }

        logger.info(f'Extracting constraints from {len(documents)} documents')

        constraints = {
            'must_have': [],
            'should_have': [],
            'must_not': [],
            'trade_offs': [],
        }

        for doc in documents:
            doc_constraints = self._extract_from_document(doc, context)
            for key in constraints:
                constraints[key].extend(doc_constraints.get(key, []))

        for key in constraints:
            constraints[key] = self._deduplicate_constraints(constraints[key])[:5]

        logger.info(
            f"Extracted {sum(len(v) for v in constraints.values())} total constraints"
        )

        return constraints

    def _extract_from_document(
        self, document: DocumentChunk, context: str
    ) -> dict[str, list[str]]:
        """Extract constraints from a single document.

        Args:
            document: Document chunk
            context: Planning context

        Returns:
            Extracted constraints
        """
        constraints = {'must_have': [], 'should_have': [], 'must_not': [], 'trade_offs': []}

        content = document.content.lower()
        doc_type = document.metadata.get('type', 'unknown')

        if doc_type == 'adr' or document.metadata.get('collection') == 'adr':
            constraints.update(self._extract_from_adr(document))
        elif doc_type == 'design_pattern':
            constraints.update(self._extract_from_pattern(document))
        elif doc_type == 'external_knowledge':
            constraints.update(self._extract_from_best_practices(document))

        return constraints

    def _extract_from_adr(self, document: DocumentChunk) -> dict[str, list[str]]:
        """Extract constraints from an ADR document.

        Args:
            document: ADR document chunk

        Returns:
            Extracted constraints
        """
        constraints = {'must_have': [], 'should_have': [], 'must_not': [], 'trade_offs': []}

        content = document.content

        required_patterns = [
            r'(?:must|required|shall)\s+(.{10,100})',
            r'(?:decision|decided to)\s+(.{10,100})',
        ]
        for pattern in required_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            for match in matches[:2]:
                cleaned = match.strip().rstrip('.,;:')
                if len(cleaned) > 10:
                    constraints['must_have'].append(cleaned)

        recommended_patterns = [
            r'(?:should|recommend|advised)\s+(.{10,100})',
            r'(?:best practice|guideline):\s*(.{10,100})',
        ]
        for pattern in recommended_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            for match in matches[:2]:
                cleaned = match.strip().rstrip('.,;:')
                if len(cleaned) > 10:
                    constraints['should_have'].append(cleaned)

        prohibited_patterns = [
            r'(?:must not|should not|avoid|prohibited)\s+(.{10,100})',
            r'(?:deprecated|obsolete):\s*(.{10,100})',
        ]
        for pattern in prohibited_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            for match in matches[:2]:
                cleaned = match.strip().rstrip('.,;:')
                if len(cleaned) > 10:
                    constraints['must_not'].append(cleaned)

        consequence_section = re.search(
            r'(?:consequence|trade-?off)s?:?\s*(.{50,300})', content, re.IGNORECASE | re.DOTALL
        )
        if consequence_section:
            trade_offs = consequence_section.group(1).strip()
            constraints['trade_offs'].append(trade_offs[:200])

        return constraints

    def _extract_from_pattern(self, document: DocumentChunk) -> dict[str, list[str]]:
        """Extract constraints from a design pattern document.

        Args:
            document: Design pattern document chunk

        Returns:
            Extracted constraints
        """
        constraints = {'must_have': [], 'should_have': [], 'must_not': [], 'trade_offs': []}

        pattern_type = document.metadata.get('pattern_type', 'unknown')
        pattern_name = document.metadata.get('name', 'Unknown')

        constraints['should_have'].append(
            f"Consider using {pattern_type} pattern ({pattern_name})"
        )

        content = document.content

        if 'singleton' in pattern_type.lower():
            constraints['must_have'].append('Ensure thread-safe instance creation')
            constraints['must_not'].append('Create multiple instances of singleton class')

        elif 'factory' in pattern_type.lower():
            constraints['should_have'].append('Centralize object creation logic')
            constraints['trade_offs'].append(
                'Factory pattern adds abstraction but may increase complexity'
            )

        elif 'repository' in pattern_type.lower():
            constraints['must_have'].append('Separate data access logic from business logic')
            constraints['should_have'].append('Implement CRUD operations consistently')

        return constraints

    def _extract_from_best_practices(
        self, document: DocumentChunk
    ) -> dict[str, list[str]]:
        """Extract constraints from best practices documentation.

        Args:
            document: Best practices document chunk

        Returns:
            Extracted constraints
        """
        constraints = {'must_have': [], 'should_have': [], 'must_not': [], 'trade_offs': []}

        content = document.content
        category = document.metadata.get('category', 'general')

        if category == 'security':
            security_patterns = [
                r'(?:always|must)\s+(.{10,100})',
                r'(?:never|avoid)\s+(.{10,100})',
            ]
            for pattern in security_patterns[:1]:
                matches = re.findall(pattern, content, re.IGNORECASE)
                for match in matches[:2]:
                    cleaned = match.strip().rstrip('.,;:')
                    if 'never' in pattern or 'avoid' in pattern:
                        constraints['must_not'].append(cleaned)
                    else:
                        constraints['must_have'].append(cleaned)

        elif category == 'architecture':
            arch_recommendations = re.findall(
                r'\d+\.\s+\*\*(.+?)\*\*:?\s*(.{20,150})', content, re.DOTALL
            )
            for title, description in arch_recommendations[:3]:
                constraints['should_have'].append(f"{title}: {description.strip()[:100]}")

        return constraints

    def _deduplicate_constraints(self, constraints: list[str]) -> list[str]:
        """Remove duplicate or very similar constraints.

        Args:
            constraints: List of constraints

        Returns:
            Deduplicated list
        """
        if not constraints:
            return []

        unique = []
        seen_lower = set()

        for constraint in constraints:
            constraint_lower = constraint.lower().strip()
            constraint_normalized = ' '.join(constraint_lower.split())

            if constraint_normalized not in seen_lower:
                unique.append(constraint)
                seen_lower.add(constraint_normalized)

        return unique

    async def extract_decision_points(
        self, plan_text: str
    ) -> list[dict[str, str]]:
        """Extract decision points from a plan that require architectural input.

        Args:
            plan_text: Plan text

        Returns:
            List of decision points
        """
        decision_patterns = [
            r'(?:decide|choose|select)\s+(.{10,100})',
            r'(?:option|alternative)s?:\s*(.{10,100})',
            r'(?:consider|evaluate)\s+(.{10,100})',
        ]

        decision_points = []

        for pattern in decision_patterns:
            matches = re.findall(pattern, plan_text, re.IGNORECASE)
            for match in matches:
                cleaned = match.strip().rstrip('.,;:')
                if len(cleaned) > 15 and cleaned not in [dp['text'] for dp in decision_points]:
                    decision_points.append(
                        {'text': cleaned, 'type': 'decision', 'resolved': False}
                    )

        return decision_points[:10]
