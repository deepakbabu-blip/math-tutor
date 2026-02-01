"""
Collaboration service: approval workflow between developers/QA and SMEs.

- Developers/QA propose examples (from Builder or Observability) as golden.
- SMEs define what good looks like (criteria) and approve/reject examples.
- Approved golden examples feed into test suites for regression.
"""

from datetime import datetime
from typing import List, Optional

from .models import (
    ApprovalStatus,
    DatasetExample,
    ExampleCriteria,
    PersonaType,
)
from .store import ADLCDatasetStore


class CollaborationService:
    """Approval workflow and SME/Dev collaboration on dataset examples."""

    def __init__(self, store: ADLCDatasetStore):
        self._store = store

    def propose_as_golden(self, example_id: str, proposed_by: PersonaType = PersonaType.DEVELOPER) -> Optional[DatasetExample]:
        """Developer/QA proposes an example as golden (awaiting SME approval)."""
        return self._store.update_example(
            example_id,
            status=ApprovalStatus.PROPOSED,
            proposed_by=proposed_by,
        )

    def approve_golden(
        self,
        example_id: str,
        approved_by: PersonaType = PersonaType.SME,
        criteria: Optional[ExampleCriteria] = None,
    ) -> Optional[DatasetExample]:
        """SME approves an example as golden (what good looks like)."""
        ex = self._store.get_example(example_id)
        if not ex:
            return None
        updates = {
            "status": ApprovalStatus.APPROVED_GOLDEN,
            "approved_by": approved_by,
            "approved_at": datetime.utcnow(),
        }
        if criteria is not None:
            updates["criteria"] = criteria
        return self._store.update_example(example_id, **updates)

    def reject(self, example_id: str, note: Optional[str] = None) -> Optional[DatasetExample]:
        """SME (or Dev) rejects an example from golden consideration."""
        ex = self._store.get_example(example_id)
        if not ex:
            return None
        updates: dict = {"status": ApprovalStatus.REJECTED}
        if note:
            updates["notes"] = (ex.notes or "") + f" [Rejected: {note}]"
        return self._store.update_example(example_id, **updates)

    def set_criteria(self, example_id: str, criteria: ExampleCriteria) -> Optional[DatasetExample]:
        """SME sets or updates 'what good looks like' for an example."""
        return self._store.update_example(example_id, criteria=criteria)

    def list_pending_approval(self, dataset_id: Optional[str] = None, agent_id: Optional[str] = None) -> List[DatasetExample]:
        """List examples proposed as golden and awaiting SME approval."""
        examples = self._store.list_examples(status=ApprovalStatus.PROPOSED)
        if dataset_id:
            examples = [e for e in examples if e.dataset_id == dataset_id]
        if agent_id:
            examples = [e for e in examples if e.agent_id == agent_id]
        return examples

    def list_approved_golden(self, dataset_id: Optional[str] = None, agent_id: Optional[str] = None) -> List[DatasetExample]:
        """List SME-approved golden examples (for building test suites)."""
        examples = self._store.list_examples(status=ApprovalStatus.APPROVED_GOLDEN)
        if dataset_id:
            examples = [e for e in examples if e.dataset_id == dataset_id]
        if agent_id:
            examples = [e for e in examples if e.agent_id == agent_id]
        return examples
