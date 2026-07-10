"""QA agent for validating architectural decisions."""

import re
from typing import Any

from openhands.core.logger import openhands_logger as logger
from openhands.rag.vector_store import VectorStore


class QAAgent:
    """Validates architectural decisions for consistency and quality.

    Checks plans against existing ADRs, security requirements, and
    performance implications to identify potential issues early.
    """

    def __init__(self, vector_store: VectorStore | None = None):
        """Initialize QA agent.

        Args:
            vector_store: Optional vector store for validation queries
        """
        self.vector_store = vector_store

    async def validate_plan(self, plan: str) -> dict[str, Any]:
        """Validate a plan for architectural consistency and quality.

        Args:
            plan: Plan text to validate

        Returns:
            Validation results dictionary
        """
        logger.info('Starting plan validation')

        results = {
            'conflicts': [],
            'security_issues': [],
            'performance_warnings': [],
            'recommendations': [],
        }

        decisions = self._parse_architectural_decisions(plan)
        logger.debug(f'Found {len(decisions)} architectural decisions to validate')

        if self.vector_store:
            conflicts = await self._check_adr_consistency(decisions)
            results['conflicts'].extend(conflicts)

        security_issues = self._validate_security(plan, decisions)
        results['security_issues'].extend(security_issues)

        performance_warnings = self._assess_performance(plan, decisions)
        results['performance_warnings'].extend(performance_warnings)

        recommendations = self._generate_recommendations(plan)
        results['recommendations'].extend(recommendations)

        logger.info(
            f"Validation complete: {len(results['conflicts'])} conflicts, "
            f"{len(results['security_issues'])} security issues, "
            f"{len(results['performance_warnings'])} performance warnings"
        )

        return results

    def _parse_architectural_decisions(self, plan: str) -> list[dict[str, str]]:
        """Parse architectural decisions from plan text.

        Args:
            plan: Plan text

        Returns:
            List of decisions
        """
        decisions = []

        decision_patterns = [
            r'(?:use|implement|adopt)\s+([A-Z][A-Za-z0-9\s]+(?:for|to)\s+.{10,100})',
            r'(?:decision|chose):\s*(.{15,150})',
            r'\*\*Decision\*\*:\s*(.{15,150})',
        ]

        for pattern in decision_patterns:
            matches = re.findall(pattern, plan, re.MULTILINE)
            for match in matches:
                cleaned = match.strip().rstrip('.,;:')
                if len(cleaned) > 15:
                    decisions.append({'text': cleaned, 'source': 'plan'})

        return decisions

    async def _check_adr_consistency(
        self, decisions: list[dict[str, str]]
    ) -> list[str]:
        """Check decisions against existing ADRs for conflicts.

        Args:
            decisions: List of decisions to check

        Returns:
            List of conflict descriptions
        """
        if not self.vector_store:
            return []

        conflicts = []

        for decision in decisions[:5]:
            try:
                related_adrs = await self.vector_store.search(
                    query=decision['text'], filters={'status': 'accepted'}, top_k=2
                )

                for adr in related_adrs:
                    potential_conflict = self._detect_conflict(decision['text'], adr.content)
                    if potential_conflict:
                        conflicts.append(
                            f"Decision '{decision['text'][:50]}...' may conflict with ADR '{adr.metadata.get('title', 'Unknown')}'"
                        )

            except Exception as e:
                logger.error(f'Error checking ADR consistency: {e}')

        return conflicts

    def _detect_conflict(self, decision: str, adr_content: str) -> bool:
        """Detect if a decision conflicts with an ADR.

        Args:
            decision: Decision text
            adr_content: ADR content

        Returns:
            True if conflict detected
        """
        decision_lower = decision.lower()
        adr_lower = adr_content.lower()

        conflict_indicators = [
            ('use', 'deprecated'),
            ('implement', 'must not'),
            ('adopt', 'prohibited'),
            ('create', 'avoid'),
        ]

        for action, prohibition in conflict_indicators:
            if action in decision_lower and prohibition in adr_lower:
                return True

        return False

    def _validate_security(
        self, plan: str, decisions: list[dict[str, str]]
    ) -> list[str]:
        """Validate security considerations in the plan.

        Args:
            plan: Plan text
            decisions: List of decisions

        Returns:
            List of security issues
        """
        issues = []

        plan_lower = plan.lower()

        security_keywords = {
            'authentication': ['password', 'token', 'session', 'login'],
            'authorization': ['permission', 'role', 'access control', 'rbac'],
            'data_protection': ['encrypt', 'hash', 'secure', 'sensitive'],
            'input_validation': ['validate', 'sanitize', 'input', 'xss', 'injection'],
        }

        for category, keywords in security_keywords.items():
            if any(keyword in plan_lower for keyword in keywords):
                if 'security' not in plan_lower and 'secure' not in plan_lower:
                    issues.append(
                        f"Plan mentions {category} but doesn't explicitly address security considerations"
                    )

        if 'api' in plan_lower or 'endpoint' in plan_lower:
            if 'authentication' not in plan_lower and 'auth' not in plan_lower:
                issues.append(
                    'Plan involves API development but doesn\'t mention authentication'
                )

        if 'database' in plan_lower or 'sql' in plan_lower:
            if 'injection' not in plan_lower and 'parameterized' not in plan_lower:
                issues.append(
                    'Plan involves database access but doesn\'t mention SQL injection protection'
                )

        return issues

    def _assess_performance(
        self, plan: str, decisions: list[dict[str, str]]
    ) -> list[str]:
        """Assess performance implications of the plan.

        Args:
            plan: Plan text
            decisions: List of decisions

        Returns:
            List of performance warnings
        """
        warnings = []

        plan_lower = plan.lower()

        if 'n+1' in plan_lower or 'query' in plan_lower:
            if 'eager loading' not in plan_lower and 'batch' not in plan_lower:
                warnings.append('Consider addressing N+1 query problem with eager loading or batching')

        if 'cache' not in plan_lower:
            if any(
                keyword in plan_lower
                for keyword in ['frequent', 'repeated', 'heavy', 'expensive']
            ):
                warnings.append('Consider adding caching strategy for frequently accessed data')

        if 'pagination' not in plan_lower:
            if any(keyword in plan_lower for keyword in ['list', 'all', 'fetch', 'retrieve']):
                warnings.append('Consider implementing pagination for large result sets')

        if 'index' not in plan_lower and 'database' in plan_lower:
            if 'query' in plan_lower or 'search' in plan_lower:
                warnings.append('Ensure appropriate database indexes are created for query performance')

        if 'async' not in plan_lower and 'await' not in plan_lower:
            if any(
                keyword in plan_lower
                for keyword in ['api call', 'external', 'network', 'http request']
            ):
                warnings.append('Consider using async/await for I/O operations to improve performance')

        return warnings

    def _generate_recommendations(self, plan: str) -> list[str]:
        """Generate recommendations for improving the plan.

        Args:
            plan: Plan text

        Returns:
            List of recommendations
        """
        recommendations = []

        plan_lower = plan.lower()

        if 'test' not in plan_lower:
            recommendations.append('Add testing strategy (unit tests, integration tests)')

        if 'log' not in plan_lower and 'monitor' not in plan_lower:
            recommendations.append('Include logging and monitoring considerations')

        if 'error' not in plan_lower and 'exception' not in plan_lower:
            recommendations.append('Document error handling approach')

        if 'migration' in plan_lower or 'database' in plan_lower:
            if 'rollback' not in plan_lower and 'backup' not in plan_lower:
                recommendations.append('Include database migration rollback strategy')

        if 'deploy' in plan_lower or 'release' in plan_lower:
            if 'rollback' not in plan_lower:
                recommendations.append('Document deployment rollback procedure')

        return recommendations[:5]
