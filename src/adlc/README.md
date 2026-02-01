# ADLC Shared Dataset – Testing Center Prototype

Unified **shared dataset** concept across the Agent Development Lifecycle (ADLC): Agent Builder, Testing Center, and Observability. Enables deeper collaboration between **developers/QA** (build, run tests, fix) and **business owners/SMEs** (define what good looks like, approve golden examples, promote prod sessions) and powers **golden datasets** and **regression test suites**.

## Concepts

| Concept | Description |
|--------|-------------|
| **DatasetExample** | Single input + expected output or criteria. Can come from **Builder** (unit test) or **Observability** (prod session). |
| **GoldenDataset** | Named collection of examples. Becomes the source of truth for “what good looks like.” |
| **TestCase** | Reference to a dataset example used in a test suite. |
| **TestSuite** | Named set of test cases for regression runs. |
| **Personas** | **Developer/QA**: add from Builder, run suites, fix failures. **SME**: define criteria, approve golden, promote from Observability. |
| **Approval flow** | Examples can be Draft → Proposed (by Dev) → Approved Golden (by SME) or Rejected. |

## Data flow

```
Agent Builder (unit tests)     Observability (prod sessions)
        │                                │
        ▼                                ▼
   Add to dataset              Promote session to dataset
        │                                │
        └────────────┬───────────────────┘
                     ▼
            Shared Golden Dataset
                     │
        ┌────────────┼────────────┐
        ▼            ▼            ▼
   Propose      SME approve   Test suite
   as golden    / reject      (regression)
                     │
                     ▼
            Regression runs (pass/fail)
```

## Project layout

```
src/adlc/
  __init__.py      # Public API
  models.py        # DatasetExample, GoldenDataset, TestSuite, TestCase, personas, approval status
  store.py         # In-memory + JSON persistence (ADLCDatasetStore)
  builder.py       # Add examples from Builder unit tests (BuilderIntegration)
  observability.py # Promote Observability sessions to examples (ObservabilityIntegration)
  runner.py        # Run test suites against an agent (TestSuiteRunner)
  collaboration.py # Propose/approve/reject golden (CollaborationService)
  demo.py          # End-to-end demo script
  README.md        # This file
```

## Quick start

1. **Run the demo** (no DB or agent required; uses a mock agent):

   ```bash
   cd /path/to/project
   python -m src.adlc.demo
   ```

   This will:
   - Create a golden dataset for a “math_tutor” agent
   - Add an example from the Builder (unit test)
   - Promote a prod session from Observability (SME)
   - Propose and approve examples as golden (collaboration)
   - Create a test suite and run regression (mock agent)

2. **Use in code**

   ```python
   from src.adlc import (
       ADLCDatasetStore,
       BuilderIntegration,
       ObservabilityIntegration,
       CollaborationService,
       TestSuiteRunner,
   )
   from src.adlc.models import PersonaType, ExampleCriteria

   store = ADLCDatasetStore()  # uses data/adlc/ by default
   builder = BuilderIntegration(store)
   observability = ObservabilityIntegration(store)
   collaboration = CollaborationService(store)
   runner = TestSuiteRunner(store)

   # Create dataset and add from Builder
   ds = store.create_dataset("My Golden Set", agent_id="my_agent", created_by=PersonaType.DEVELOPER)
   builder.add_from_unit_test(
       agent_id="my_agent", dataset_id=ds.id, unit_test_id="ut_1",
       input_payload={"messages": [{"role": "user", "content": "Hello"}]},
       expected_output={"messages": [{"role": "assistant", "content": "Hi there."}]},
   )

   # Promote from Observability (SME)
   inp, out = observability.session_to_input_output("User said this", "Agent said that")
   observability.promote_session_to_example(
       agent_id="my_agent", dataset_id=ds.id, trace_id="trace_1",
       input_payload=inp, actual_output=out, added_by=PersonaType.SME, mark_as_golden=True,
   )

   # Approve proposed example (SME)
   collaboration.propose_as_golden(example_id, proposed_by=PersonaType.DEVELOPER)
   collaboration.approve_golden(example_id, approved_by=PersonaType.SME, criteria=ExampleCriteria(...))

   # Create suite and run regression
   suite = store.create_test_suite("Regression v1", agent_id="my_agent", dataset_id=ds.id)
   store.add_all_dataset_examples_to_suite(suite.id, only_approved=True)
   runner.set_invoke_agent(your_agent_invoker)  # (agent_id, input_payload, timeout) -> output
   result = runner.run_suite(suite.id)
   # result.passed, result.failed, result.results
   ```

## Agent invoker

`TestSuiteRunner` needs an **invoke_agent** function:

- Signature: `(agent_id: str, input_payload: dict, timeout_seconds: float | None) -> dict`
- `input_payload`: e.g. `{"messages": [{"role": "user", "content": "..."}]}` (agent-specific).
- Return: agent output in the same shape as your **expected_output** / **criteria** (e.g. `{"messages": [{"role": "assistant", "content": "..."}]}`).

Wire this to your Agent Builder runtime or your Observability-backed agent so regression runs use the real agent.

## Persistence

- Default directory: `data/adlc/` (under project root). Override with `ADLCDatasetStore(data_dir=Path(...))`.
- JSON files: `examples.json`, `datasets.json`, `test_cases.json`, `test_suites.json`.
- Set `persist=False` for in-memory only.

## Extending

- **Criteria types**: Add `llm_judge` or custom rule types in `runner._evaluate_criteria_rule` and in `ExampleCriteria.type`.
- **Observability**: Implement `session_to_input_output` (or equivalent) for your session/trace shape and call `promote_session_to_example` from your Observability UI/API.
- **Builder**: From your Builder unit test run, call `add_from_unit_test` or `add_from_unit_test_result` with the test input and (optionally) actual output as expected.

This prototype is intended to make the ADLC workflow seamless by sharing one dataset concept across Builder, Observability, and the Testing Center, with clear roles for developers/QA and SMEs.
