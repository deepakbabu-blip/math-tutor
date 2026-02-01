"""
Observability integration: promote production sessions to dataset examples.

Business owners/SMEs analyze prod sessions in Observability; they can
"Promote to dataset" or "Mark as golden" to turn a good session into a
shared example for regression and alignment with what good looks like.
"""

from datetime import datetime
from typing import Any, Dict, Optional

from .models import (
    DatasetExample,
    ExampleCriteria,
    PersonaType,
    SourceType,
    ApprovalStatus,
)
from .store import ADLCDatasetStore


class ObservabilityIntegration:
    """Promote Observability traces/sessions to dataset examples."""

    def __init__(self, store: ADLCDatasetStore):
        self._store = store

    def promote_session_to_example(
        self,
        agent_id: str,
        dataset_id: str,
        trace_id: str,
        input_payload: Dict[str, Any],
        actual_output: Dict[str, Any],
        criteria: Optional[ExampleCriteria] = None,
        added_by: PersonaType = PersonaType.SME,
        mark_as_golden: bool = False,
        notes: Optional[str] = None,
    ) -> DatasetExample:
        """
        Promote a prod session (from Observability) to a dataset example.

        If mark_as_golden=True, status is set to APPROVED_GOLDEN (SME approval).
        Otherwise DRAFT; SME can approve later via CollaborationService.
        """
        dataset = self._store.get_dataset(dataset_id)
        if not dataset:
            raise ValueError(f"Dataset {dataset_id} not found")
        if dataset.agent_id != agent_id:
            raise ValueError("Dataset agent_id must match agent_id")

        example_id = self._store._new_id("ex")
        status = ApprovalStatus.APPROVED_GOLDEN if mark_as_golden else ApprovalStatus.DRAFT
        example = DatasetExample(
            id=example_id,
            agent_id=agent_id,
            dataset_id=dataset_id,
            input_payload=input_payload,
            expected_output=actual_output,  # Use session output as expected for regression
            criteria=criteria,
            source=SourceType.OBSERVABILITY,
            source_trace_id=trace_id,
            added_by=added_by,
            status=status,
            approved_by=PersonaType.SME if mark_as_golden else None,
            approved_at=datetime.utcnow() if mark_as_golden else None,
            notes=notes or f"Promoted from Observability trace {trace_id}",
        )
        return self._store.add_example(example)

    def session_to_input_output(
        self,
        user_message: str,
        agent_response: str,
        extra_context: Optional[Dict[str, Any]] = None,
    ) -> tuple[Dict[str, Any], Dict[str, Any]]:
        """
        Convert a simple session (user message + agent response) into
        input_payload and actual_output for promote_session_to_example.

        Override or extend for agent-specific shapes (e.g. multi-turn, state).
        """
        input_payload = {
            "messages": [{"role": "user", "content": user_message}],
            **(extra_context or {}),
        }
        actual_output = {
            "messages": [{"role": "assistant", "content": agent_response}],
        }
        return input_payload, actual_output
