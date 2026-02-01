"""
Builder integration: add dataset examples from Agent Builder unit tests.

Developers/QA run unit tests in Builder; they can "Add to dataset" to create
a shared example (input + expected output or criteria) that flows into golden
datasets and test suites.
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


class BuilderIntegration:
    """Add examples from Builder unit test runs."""

    def __init__(self, store: ADLCDatasetStore):
        self._store = store

    def add_from_unit_test(
        self,
        agent_id: str,
        dataset_id: str,
        unit_test_id: str,
        input_payload: Dict[str, Any],
        expected_output: Optional[Dict[str, Any]] = None,
        criteria: Optional[ExampleCriteria] = None,
        added_by: PersonaType = PersonaType.DEVELOPER,
        notes: Optional[str] = None,
    ) -> DatasetExample:
        """
        Create a dataset example from a Builder unit test run.

        Either expected_output (exact match) or criteria (what good looks like) should be set.
        """
        dataset = self._store.get_dataset(dataset_id)
        if not dataset:
            raise ValueError(f"Dataset {dataset_id} not found")
        if dataset.agent_id != agent_id:
            raise ValueError("Dataset agent_id must match agent_id")

        example_id = self._store._new_id("ex")
        example = DatasetExample(
            id=example_id,
            agent_id=agent_id,
            dataset_id=dataset_id,
            input_payload=input_payload,
            expected_output=expected_output,
            criteria=criteria,
            source=SourceType.BUILDER,
            source_unit_test_id=unit_test_id,
            added_by=added_by,
            status=ApprovalStatus.DRAFT,
            notes=notes,
        )
        return self._store.add_example(example)

    def add_from_unit_test_result(
        self,
        agent_id: str,
        dataset_id: str,
        unit_test_id: str,
        input_payload: Dict[str, Any],
        actual_output: Dict[str, Any],
        use_actual_as_expected: bool = True,
        added_by: PersonaType = PersonaType.DEVELOPER,
    ) -> DatasetExample:
        """
        After a unit test passes, add it as an example using the actual output
        as the expected (golden) output for regression.
        """
        expected = actual_output if use_actual_as_expected else None
        return self.add_from_unit_test(
            agent_id=agent_id,
            dataset_id=dataset_id,
            unit_test_id=unit_test_id,
            input_payload=input_payload,
            expected_output=expected,
            added_by=added_by,
            notes="From Builder unit test (actual output as expected).",
        )
