"""Tool for reporting quality gate status during orchestration."""

from typing import Any

from openhands.core.logger import openhands_logger as logger


class ReportQualityGateTool:
    """Tool for agents to report quality gate status."""

    def __init__(self, event_emitter=None):
        """Initialize quality gate tool.

        Args:
            event_emitter: Event emitter for monitoring
        """
        self.event_emitter = event_emitter

    async def report_gate(
        self,
        gate_id: str,
        gate_name: str,
        status: str,
        evidence: dict[str, Any],
    ) -> dict[str, str]:
        """Report quality gate status.

        Args:
            gate_id: Gate identifier
            gate_name: Human-readable gate name
            status: pass, fail, or blocked
            evidence: Evidence supporting the status

        Returns:
            Confirmation dictionary
        """
        if self.event_emitter:
            await self.event_emitter.emit_quality_gate_checked(
                gate_id=gate_id,
                gate_name=gate_name,
                status=status,
                evidence=evidence,
            )

        logger.info(f'Quality gate reported: {gate_id} ({gate_name}) → {status.upper()}')

        return {
            'gate_id': gate_id,
            'status': status,
            'message': f'Gate {gate_id} {status}',
        }

    def get_schema(self) -> dict[str, Any]:
        """Get tool schema for function calling.

        Returns:
            Tool schema dictionary
        """
        return {
            'name': 'report_quality_gate',
            'description': 'Report quality gate check results (pass/fail/blocked)',
            'parameters': {
                'type': 'object',
                'properties': {
                    'gate_id': {
                        'type': 'string',
                        'description': 'Quality gate identifier (e.g., gate-5.1)',
                    },
                    'gate_name': {
                        'type': 'string',
                        'description': 'Human-readable gate name',
                    },
                    'status': {
                        'type': 'string',
                        'enum': ['pass', 'fail', 'blocked'],
                        'description': 'Gate check result',
                    },
                    'evidence': {
                        'type': 'object',
                        'description': 'Evidence supporting the status (test results, metrics, etc.)',
                    },
                },
                'required': ['gate_id', 'gate_name', 'status', 'evidence'],
            },
        }
