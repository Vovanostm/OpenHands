"""Quality gates for blocking on failures in orchestration workflow."""

from enum import Enum
from typing import Any

from openhands.core.logger import openhands_logger as logger


class GateStatus(str, Enum):
    """Quality gate status."""

    PASS = 'pass'
    FAIL = 'fail'
    BLOCKED = 'blocked'
    PENDING = 'pending'


class QualityGate:
    """Base class for quality gates."""

    def __init__(self, gate_id: str, name: str, blocking: bool = True):
        """Initialize quality gate.

        Args:
            gate_id: Unique gate identifier
            name: Human-readable gate name
            blocking: Whether failures block pipeline
        """
        self.gate_id = gate_id
        self.name = name
        self.blocking = blocking
        self.status = GateStatus.PENDING
        self.evidence: dict[str, Any] = {}

    async def check(self, context: dict[str, Any]) -> GateStatus:
        """Check if gate conditions are met.

        Args:
            context: Context for gate evaluation

        Returns:
            Gate status
        """
        raise NotImplementedError

    def get_failure_message(self) -> str:
        """Get failure message with remediation steps.

        Returns:
            Failure message
        """
        raise NotImplementedError


class IntegrationTestGate(QualityGate):
    """Gate that blocks if integration tests fail."""

    def __init__(self):
        """Initialize integration test gate."""
        super().__init__(
            gate_id='gate-5.1',
            name='Integration Tests Must Pass',
            blocking=True,
        )

    async def check(self, context: dict[str, Any]) -> GateStatus:
        """Check integration test results.

        Args:
            context: Must contain 'test_results' with pass/fail counts

        Returns:
            PASS if all tests pass, BLOCKED if any fail
        """
        test_results = context.get('test_results', {})
        total_tests = test_results.get('total', 0)
        passed_tests = test_results.get('passed', 0)
        failed_tests = test_results.get('failed', 0)

        self.evidence = {
            'total': total_tests,
            'passed': passed_tests,
            'failed': failed_tests,
            'pass_rate': (passed_tests / total_tests * 100) if total_tests > 0 else 0,
        }

        if failed_tests > 0:
            self.status = GateStatus.BLOCKED
            logger.error(f"Gate {self.gate_id} BLOCKED: {failed_tests}/{total_tests} integration tests failed")
        else:
            self.status = GateStatus.PASS
            logger.info(f"Gate {self.gate_id} PASS: All {total_tests} integration tests passed")

        return self.status

    def get_failure_message(self) -> str:
        """Get failure message."""
        return f"""Gate {self.gate_id} BLOCKED: Integration Test Failures

**Failed:** {self.evidence.get('failed', 0)}/{self.evidence.get('total', 0)} tests
**Pass Rate:** {self.evidence.get('pass_rate', 0):.1f}%

**Required:** 100% pass rate

**Action Required:**
1. Review failed test output
2. Fix root causes
3. Re-run integration tests
4. Gate will unblock when all tests pass

DO NOT PROCEED to Phase 6 until this gate passes."""


class SmokeTestGate(QualityGate):
    """Gate that blocks if critical smoke tests fail."""

    def __init__(self):
        """Initialize smoke test gate."""
        super().__init__(
            gate_id='gate-6.6',
            name='Smoke Tests Must Pass',
            blocking=True,
        )

    async def check(self, context: dict[str, Any]) -> GateStatus:
        """Check smoke test results.

        Args:
            context: Must contain 'smoke_tests' with results

        Returns:
            PASS if all critical tests pass, BLOCKED if any fail
        """
        smoke_tests = context.get('smoke_tests', {})
        critical_tests = [
            'no_game_over_on_load',
            'ui_elements_visible',
            'initial_state_valid',
            'no_console_errors',
            'app_responsive',
            'screenshots_captured',
        ]

        results = {test: smoke_tests.get(test, False) for test in critical_tests}
        failed_tests = [test for test, passed in results.items() if not passed]

        self.evidence = {
            'results': results,
            'failed_tests': failed_tests,
            'critical_count': len(critical_tests),
        }

        if failed_tests:
            self.status = GateStatus.BLOCKED
            logger.error(f"Gate {self.gate_id} BLOCKED: {len(failed_tests)} critical smoke tests failed")
        else:
            self.status = GateStatus.PASS
            logger.info(f"Gate {self.gate_id} PASS: All {len(critical_tests)} smoke tests passed")

        return self.status

    def get_failure_message(self) -> str:
        """Get failure message."""
        failed = self.evidence.get('failed_tests', [])
        return f"""Gate {self.gate_id} BLOCKED: Critical Smoke Tests Failed

**Failed Tests:** {', '.join(failed)}

**Impact:** Critical user-facing bugs detected

**Action Required:**
1. Review smoke test screenshots in smoke-screenshots/
2. Fix root causes of failures
3. Re-run smoke tests
4. All 6 critical tests must pass

DO NOT PROCEED to Phase 7 until smoke tests pass."""


class ArchitectureValidationGate(QualityGate):
    """Gate that validates architecture integrity."""

    def __init__(self):
        """Initialize architecture validation gate."""
        super().__init__(
            gate_id='gate-6.5',
            name='Architecture Validation',
            blocking=True,
        )

    async def check(self, context: dict[str, Any]) -> GateStatus:
        """Check architecture validation results.

        Args:
            context: Must contain 'validation_results'

        Returns:
            PASS if architecture is sound, BLOCKED if violations found
        """
        validation = context.get('validation_results', {})
        violations = validation.get('violations', [])
        warnings = validation.get('warnings', [])

        self.evidence = {
            'violations': violations,
            'warnings': warnings,
            'violation_count': len(violations),
            'warning_count': len(warnings),
        }

        if violations:
            self.status = GateStatus.BLOCKED
            logger.error(f"Gate {self.gate_id} BLOCKED: {len(violations)} architecture violations")
        elif warnings:
            self.status = GateStatus.PASS
            logger.warning(f"Gate {self.gate_id} PASS with {len(warnings)} warnings")
        else:
            self.status = GateStatus.PASS
            logger.info(f"Gate {self.gate_id} PASS: Architecture validated")

        return self.status

    def get_failure_message(self) -> str:
        """Get failure message."""
        violations = self.evidence.get('violations', [])
        return f"""Gate {self.gate_id} BLOCKED: Architecture Violations

**Violations Found:** {len(violations)}

{chr(10).join(f'- {v}' for v in violations[:5])}

**Action Required:**
1. Review ARCHITECTURE_VALIDATION.md
2. Fix design violations
3. Ensure initial state matches runtime expectations
4. Re-run validation

Architecture must be sound before E2E testing."""
