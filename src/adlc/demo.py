"""
ADLC Shared Dataset prototype – demo script.

Demonstrates:
1. Create a golden dataset for an agent (e.g. Math Tutor).
2. Builder: add examples from unit tests (developer/QA).
3. Observability: promote prod sessions to dataset (SME).
4. Collaboration: SME approves examples as golden.
5. Create a test suite from the dataset and run regression.
"""

import sys
from pathlib import Path
from typing import Optional

# Ensure project root is on path
project_root = Path(__file__).resolve().parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from src.adlc.store import ADLCDatasetStore
from src.adlc.builder import BuilderIntegration
from src.adlc.observability import ObservabilityIntegration
from src.adlc.collaboration import CollaborationService
from src.adlc.runner import TestSuiteRunner
from src.adlc.models import (
    PersonaType,
    ExampleCriteria,
    SourceType,
    ApprovalStatus,
)


def mock_invoke_agent(agent_id: str, input_payload: dict, timeout_seconds: Optional[float] = None) -> dict:
    """Mock agent: echo user message as assistant response for demo."""
    messages = input_payload.get("messages", [])
    user_content = messages[0].get("content", "No input") if messages else "No input"
    return {
        "messages": [{"role": "assistant", "content": f"Mock response to: {user_content[:50]}"}],
    }


def main() -> None:
    print("=== ADLC Shared Dataset Prototype Demo ===\n")

    # 1. Store and services (in-memory for demo; use data_dir + persist=True to save to disk)
    store = ADLCDatasetStore(persist=False)
    builder = BuilderIntegration(store)
    observability = ObservabilityIntegration(store)
    collaboration = CollaborationService(store)
    runner = TestSuiteRunner(store, invoke_agent=mock_invoke_agent)

    agent_id = "math_tutor"

    # 2. Create golden dataset
    ds = store.create_dataset(
        name="Math Tutor – Golden Q&A",
        agent_id=agent_id,
        description="Examples of good student–tutor interactions for regression.",
        created_by=PersonaType.DEVELOPER,
    )
    print(f"Created dataset: {ds.name} (id={ds.id})\n")

    # 3. Builder: add from unit test (developer)
    ex_builder = builder.add_from_unit_test(
        agent_id=agent_id,
        dataset_id=ds.id,
        unit_test_id="ut_001",
        input_payload={"messages": [{"role": "user", "content": "What is 2 + 2?"}]},
        expected_output={"messages": [{"role": "assistant", "content": "2 + 2 equals 4."}]},
        added_by=PersonaType.DEVELOPER,
        notes="From Builder unit test.",
    )
    print(f"Builder: added example from unit test (id={ex_builder.id}, source={ex_builder.source})\n")

    # 4. Observability: promote prod session (SME)
    input_payload, actual_output = observability.session_to_input_output(
        "How do I find the derivative of x^2?",
        "To find the derivative of x^2, use the power rule: bring down the exponent and reduce the power by 1. So d/dx(x^2) = 2x.",
    )
    ex_obs = observability.promote_session_to_example(
        agent_id=agent_id,
        dataset_id=ds.id,
        trace_id="trace_prod_001",
        input_payload=input_payload,
        actual_output=actual_output,
        added_by=PersonaType.SME,
        mark_as_golden=True,
        notes="Good prod session – SME promoted and approved.",
    )
    print(f"Observability: promoted session to example (id={ex_obs.id}, source={ex_obs.source}, status={ex_obs.status})\n")

    # 5. Collaboration: propose builder example, SME approve with criteria
    collaboration.propose_as_golden(ex_builder.id, proposed_by=PersonaType.DEVELOPER)
    collaboration.approve_golden(
        ex_builder.id,
        approved_by=PersonaType.SME,
        criteria=ExampleCriteria(
            description="Response must include the correct numerical answer.",
            type="rule",
            config={"field": "messages[].content", "contains_number": True},
        ),
    )
    print(f"Collaboration: proposed and approved example {ex_builder.id} as golden.\n")

    # Add one criteria-only example (no exact expected output) – passes if agent returns non-empty content
    ex_criteria = builder.add_from_unit_test(
        agent_id=agent_id,
        dataset_id=ds.id,
        unit_test_id="ut_002",
        input_payload={"messages": [{"role": "user", "content": "Explain limits."}]},
        expected_output=None,
        criteria=ExampleCriteria(description="Response must be non-empty.", type="rule"),
        added_by=PersonaType.QA,
    )
    collaboration.approve_golden(ex_criteria.id, approved_by=PersonaType.SME)
    print(f"Added criteria-only example {ex_criteria.id} and approved as golden.\n")

    # 6. Create test suite and add all approved examples
    suite = store.create_test_suite(
        name="Math Tutor Regression v1",
        agent_id=agent_id,
        dataset_id=ds.id,
        description="Regression suite from golden dataset.",
        created_by=PersonaType.DEVELOPER,
    )
    added = store.add_all_dataset_examples_to_suite(suite.id, only_approved=True)
    print(f"Created test suite: {suite.name} (id={suite.id}), added {added} cases.\n")

    # 7. Run test suite (mock agent)
    run_result = runner.run_suite(suite.id)
    print(f"Test run: {run_result.run_id}")
    print(f"  Total: {run_result.total}, Passed: {run_result.passed}, Failed: {run_result.failed}\n")
    for r in run_result.results:
        status = "PASS" if r.passed else "FAIL"
        err = f" – {r.error}" if r.error else ""
        print(f"  [{status}] example_id={r.example_id}{err}")

    print("\n=== Demo complete. (Use ADLCDatasetStore(data_dir=..., persist=True) to persist to disk.) ===")


if __name__ == "__main__":
    main()
