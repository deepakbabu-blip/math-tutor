"""
Test suite runner: run regression tests against an agent.

Runs each test case (dataset example) through the agent invocable,
then evaluates pass/fail via exact match or criteria (what good looks like).
"""

import time
import uuid
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from .models import (
    DatasetExample,
    ExampleCriteria,
    TestCase,
    TestRunResult,
    TestSuiteRunResult,
)
from .store import ADLCDatasetStore


def _evaluate_exact_match(expected: Dict[str, Any], actual: Dict[str, Any]) -> bool:
    """Simple exact match on key fields. Extend for nested or partial match."""
    if expected is None:
        return True
    for k, v in expected.items():
        if k not in actual:
            return False
        if isinstance(v, dict) and isinstance(actual.get(k), dict):
            if not _evaluate_exact_match(v, actual[k]):
                return False
        elif actual.get(k) != v:
            return False
    return True


def _evaluate_criteria_rule(
    criteria: ExampleCriteria,
    actual_output: Dict[str, Any],
) -> tuple[bool, Dict[str, Any]]:
    """
    Rule-based criteria evaluation. For 'exact_match' we use expected_output.
    For custom rules, extend here or use LLM judge (type llm_judge).
    """
    if criteria.type == "exact_match":
        # Caller should pass expected; here we only have actual
        return True, {"rule": "exact_match", "note": "Evaluated via expected_output"}
    # Default: pass if we have non-empty response content
    content = actual_output.get("messages") or actual_output.get("content") or str(actual_output)
    if isinstance(content, list):
        content = content[-1].get("content", "") if content else ""
    has_content = bool(content and (len(str(content).strip()) > 0))
    return has_content, {"rule": "has_content", "has_content": has_content}


class TestSuiteRunner:
    """Run test suites against an agent invocable."""

    def __init__(
        self,
        store: ADLCDatasetStore,
        invoke_agent: Optional[Callable[[str, Dict[str, Any], Optional[float]], Dict[str, Any]]] = None,
    ):
        self._store = store
        self._invoke_agent = invoke_agent

    def set_invoke_agent(self, fn: Callable[[str, Dict[str, Any], Optional[float]], Dict[str, Any]]) -> None:
        """Set the agent invoker: (agent_id, input_payload, timeout_seconds) -> output dict."""
        self._invoke_agent = fn

    def run_suite(
        self,
        suite_id: str,
        agent_id: Optional[str] = None,
        invoke_agent: Optional[Callable[[str, Dict[str, Any], Optional[float]], Dict[str, Any]]] = None,
    ) -> TestSuiteRunResult:
        """
        Run all enabled test cases in the suite. Requires invoke_agent to be set
        or passed here.
        """
        suite = self._store.get_test_suite(suite_id)
        if not suite:
            raise ValueError(f"Test suite {suite_id} not found")
        aid = agent_id or suite.agent_id
        invoker = invoke_agent or self._invoke_agent
        if not invoker:
            raise ValueError("No invoke_agent provided; set via set_invoke_agent or run_suite(..., invoke_agent=...)")

        cases = self._store.get_suite_cases(suite_id)
        run_id = f"run_{uuid.uuid4().hex[:12]}"
        results: List[TestRunResult] = []
        passed = 0
        failed = 0

        for case in cases:
            if not case.enabled:
                continue
            ex = self._store.get_example(case.example_id)
            if not ex or ex.agent_id != aid:
                continue
            timeout = case.timeout_seconds or suite.default_timeout_seconds
            start = time.perf_counter()
            err: Optional[str] = None
            actual: Optional[Dict[str, Any]] = None
            try:
                actual = invoker(aid, ex.input_payload, timeout)
            except Exception as e:
                err = str(e)
                actual = None
            duration = time.perf_counter() - start

            if err:
                results.append(
                    TestRunResult(
                        case_id=case.id,
                        example_id=case.example_id,
                        passed=False,
                        error=err,
                        duration_seconds=round(duration, 3),
                    )
                )
                failed += 1
                continue

            # Evaluate pass/fail
            if ex.expected_output is not None:
                ok = _evaluate_exact_match(ex.expected_output, actual or {})
                criteria_results = None
            elif ex.criteria is not None:
                ok, criteria_results = _evaluate_criteria_rule(ex.criteria, actual or {})
            else:
                ok = bool(actual)
                criteria_results = None

            results.append(
                TestRunResult(
                    case_id=case.id,
                    example_id=case.example_id,
                    passed=ok,
                    actual_output=actual,
                    duration_seconds=round(duration, 3),
                    criteria_results=criteria_results,
                )
            )
            if ok:
                passed += 1
            else:
                failed += 1

        finished = datetime.utcnow()
        run_result = TestSuiteRunResult(
            run_id=run_id,
            suite_id=suite_id,
            agent_id=aid,
            finished_at=finished,
            total=passed + failed,
            passed=passed,
            failed=failed,
            results=results,
        )
        return run_result
