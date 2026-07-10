"""Anti-premature-stop system for preventing agents from stopping early."""

import re
from typing import Any

from openhands.core.logger import openhands_logger as logger


class AntiStopDetector:
    """Detects patterns indicating agent is about to stop prematurely."""

    STOP_PATTERNS = [
        r'foundation.*ready',
        r'ready for completion',
        r'straightforward.*remaining',
        r'estimated.*\d+-\d+\s+hours',
        r'overall assessment.*foundation',
        r'clear path forward',
        r'work.*complete.*foundation',
        r'remaining work is straightforward',
    ]

    WARNING_PHRASES = [
        'foundation is ready',
        'ready for completion',
        'straightforward remaining work',
        'clear path forward',
        'excellent foundation',
    ]

    def __init__(self, required_phases: list[str]):
        """Initialize anti-stop detector.

        Args:
            required_phases: List of phases that must be completed
        """
        self.required_phases = required_phases
        self.completed_phases: set[str] = set()

    def detect_premature_stop(self, text: str, current_phase: str) -> dict[str, Any]:
        """Detect if text contains premature stop indicators.

        Args:
            text: Text to analyze (agent output, conclusion, etc.)
            current_phase: Current phase agent is in

        Returns:
            Detection result with severity and evidence
        """
        text_lower = text.lower()

        matched_patterns = []
        for pattern in self.STOP_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE):
                matched_patterns.append(pattern)

        matched_phrases = []
        for phrase in self.WARNING_PHRASES:
            if phrase.lower() in text_lower:
                matched_phrases.append(phrase)

        phases_remaining = len(self.required_phases) - len(self.completed_phases)

        if matched_patterns or matched_phrases:
            severity = 'CRITICAL' if phases_remaining > 2 else 'WARNING'

            return {
                'detected': True,
                'severity': severity,
                'current_phase': current_phase,
                'phases_remaining': phases_remaining,
                'matched_patterns': matched_patterns,
                'matched_phrases': matched_phrases,
                'recommendation': 'CONTINUE_EXECUTION' if severity == 'CRITICAL' else 'REVIEW_COMPLETION',
            }

        return {'detected': False}

    def mark_phase_complete(self, phase: str):
        """Mark a phase as completed.

        Args:
            phase: Phase identifier
        """
        self.completed_phases.add(phase)
        logger.info(f"Phase {phase} marked complete ({len(self.completed_phases)}/{len(self.required_phases)})")

    def is_allowed_to_stop(self) -> bool:
        """Check if agent has completed all required phases.

        Returns:
            True if all phases complete
        """
        return len(self.completed_phases) >= len(self.required_phases)


class ContinuationPromptBuilder:
    """Builds continuation prompts when premature stop is detected."""

    @staticmethod
    def build_continuation_prompt(
        detection_result: dict[str, Any], remaining_work: list[str]
    ) -> str:
        """Build a continuation prompt to override premature stop.

        Args:
            detection_result: Detection result from AntiStopDetector
            remaining_work: List of remaining work items

        Returns:
            Continuation prompt
        """
        current_phase = detection_result.get('current_phase', 'unknown')
        phases_remaining = detection_result.get('phases_remaining', 0)

        prompt = f"""⚠️ CONTINUATION REQUIRED - PREMATURE STOP DETECTED

**Current Phase:** {current_phase}
**Phases Remaining:** {phases_remaining}

Your output contained phrases suggesting early completion:
{', '.join(detection_result.get('matched_phrases', [])[:3])}

However, the following work is REQUIRED and must be completed:

"""
        for i, work_item in enumerate(remaining_work, 1):
            prompt += f"{i}. {work_item}\n"

        prompt += """

DO NOT STOP. DO NOT estimate remaining time. EXECUTE all remaining phases.

ONLY stop when:
1. All phases are 100% complete
2. BLOCKER cannot be fixed after 2 attempts

Continue execution immediately."""

        return prompt
