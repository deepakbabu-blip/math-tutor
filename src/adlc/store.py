"""
ADLC dataset and test suite store.

In-memory store with optional JSON file persistence so the prototype
runs without a database. Suitable for single-tenant / dev; production
would use a proper DB.
"""

import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .models import (
    DatasetExample,
    GoldenDataset,
    TestCase,
    TestSuite,
    PersonaType,
    ApprovalStatus,
)


def _default_data_dir() -> Path:
    base = Path(__file__).resolve().parent.parent.parent
    return base / "data" / "adlc"


class ADLCDatasetStore:
    """Store for golden datasets, examples, and test suites."""

    def __init__(self, data_dir: Optional[Path] = None, persist: bool = True):
        self._data_dir = data_dir or _default_data_dir()
        self._persist = persist
        self._examples: Dict[str, DatasetExample] = {}
        self._datasets: Dict[str, GoldenDataset] = {}
        self._test_cases: Dict[str, TestCase] = {}
        self._test_suites: Dict[str, TestSuite] = {}
        if self._persist:
            self._data_dir.mkdir(parents=True, exist_ok=True)
            self._load()

    def _load(self) -> None:
        for name, filename in [
            ("examples", "examples.json"),
            ("datasets", "datasets.json"),
            ("test_cases", "test_cases.json"),
            ("test_suites", "test_suites.json"),
        ]:
            path = self._data_dir / filename
            if path.exists():
                try:
                    with open(path, "r") as f:
                        data = json.load(f)
                    if name == "examples":
                        for k, v in data.items():
                            self._examples[k] = DatasetExample(**v)
                    elif name == "datasets":
                        for k, v in data.items():
                            self._datasets[k] = GoldenDataset(**v)
                    elif name == "test_cases":
                        for k, v in data.items():
                            self._test_cases[k] = TestCase(**v)
                    elif name == "test_suites":
                        for k, v in data.items():
                            self._test_suites[k] = TestSuite(**v)
                except Exception:
                    pass

    def _save(self) -> None:
        if not self._persist:
            return
        for name, data, filename in [
            ("examples", self._examples, "examples.json"),
            ("datasets", self._datasets, "datasets.json"),
            ("test_cases", self._test_cases, "test_cases.json"),
            ("test_suites", self._test_suites, "test_suites.json"),
        ]:
            path = self._data_dir / filename
            payload = {k: v.model_dump(mode="json") for k, v in data.items()}
            with open(path, "w") as f:
                json.dump(payload, f, indent=2)

    @staticmethod
    def _new_id(prefix: str = "id") -> str:
        return f"{prefix}_{uuid.uuid4().hex[:12]}"

    # ---------- Examples ----------
    def add_example(self, example: DatasetExample) -> DatasetExample:
        if example.id in self._examples:
            raise ValueError(f"Example {example.id} already exists")
        self._examples[example.id] = example
        dataset = self._datasets.get(example.dataset_id)
        if dataset and example.id not in dataset.example_ids:
            dataset.example_ids.append(example.id)
            self._datasets[example.dataset_id] = dataset
        self._save()
        return example

    def get_example(self, example_id: str) -> Optional[DatasetExample]:
        return self._examples.get(example_id)

    def list_examples(
        self,
        agent_id: Optional[str] = None,
        dataset_id: Optional[str] = None,
        status: Optional[ApprovalStatus] = None,
        source: Optional[str] = None,
    ) -> List[DatasetExample]:
        out = list(self._examples.values())
        if agent_id:
            out = [e for e in out if e.agent_id == agent_id]
        if dataset_id:
            out = [e for e in out if e.dataset_id == dataset_id]
        if status:
            out = [e for e in out if e.status == status]
        if source:
            out = [e for e in out if e.source.value == source]
        return sorted(out, key=lambda e: e.added_at, reverse=True)

    def update_example(self, example_id: str, **kwargs: Any) -> Optional[DatasetExample]:
        ex = self._examples.get(example_id)
        if not ex:
            return None
        data = ex.model_dump()
        data.update(kwargs)
        self._examples[example_id] = DatasetExample(**data)
        self._save()
        return self._examples[example_id]

    # ---------- Golden datasets ----------
    def create_dataset(
        self,
        name: str,
        agent_id: str,
        description: Optional[str] = None,
        created_by: PersonaType = PersonaType.DEVELOPER,
    ) -> GoldenDataset:
        dataset_id = self._new_id("ds")
        dataset = GoldenDataset(
            id=dataset_id,
            name=name,
            agent_id=agent_id,
            description=description,
            created_by=created_by,
        )
        self._datasets[dataset_id] = dataset
        self._save()
        return dataset

    def get_dataset(self, dataset_id: str) -> Optional[GoldenDataset]:
        return self._datasets.get(dataset_id)

    def list_datasets(self, agent_id: Optional[str] = None) -> List[GoldenDataset]:
        out = list(self._datasets.values())
        if agent_id:
            out = [d for d in out if d.agent_id == agent_id]
        return sorted(out, key=lambda d: d.created_at, reverse=True)

    def get_dataset_with_examples(self, dataset_id: str) -> Optional[tuple[GoldenDataset, List[DatasetExample]]]:
        ds = self._datasets.get(dataset_id)
        if not ds:
            return None
        examples = [self._examples[eid] for eid in ds.example_ids if self._examples.get(eid)]
        return ds, examples

    # ---------- Test cases & suites ----------
    def create_test_suite(
        self,
        name: str,
        agent_id: str,
        dataset_id: str,
        description: Optional[str] = None,
        created_by: PersonaType = PersonaType.DEVELOPER,
        default_timeout_seconds: float = 60.0,
    ) -> TestSuite:
        suite_id = self._new_id("suite")
        suite = TestSuite(
            id=suite_id,
            name=name,
            agent_id=agent_id,
            dataset_id=dataset_id,
            description=description,
            created_by=created_by,
            default_timeout_seconds=default_timeout_seconds,
        )
        self._test_suites[suite_id] = suite
        self._save()
        return suite

    def get_test_suite(self, suite_id: str) -> Optional[TestSuite]:
        return self._test_suites.get(suite_id)

    def list_test_suites(self, agent_id: Optional[str] = None) -> List[TestSuite]:
        out = list(self._test_suites.values())
        if agent_id:
            out = [s for s in out if s.agent_id == agent_id]
        return sorted(out, key=lambda s: s.created_at, reverse=True)

    def add_case_to_suite(
        self,
        suite_id: str,
        example_id: str,
        timeout_seconds: Optional[float] = None,
    ) -> Optional[TestCase]:
        suite = self._test_suites.get(suite_id)
        if not suite:
            return None
        if self._examples.get(example_id) is None:
            return None
        case_id = self._new_id("case")
        case = TestCase(
            id=case_id,
            suite_id=suite_id,
            example_id=example_id,
            timeout_seconds=timeout_seconds,
        )
        self._test_cases[case_id] = case
        suite.case_ids.append(case_id)
        self._test_suites[suite_id] = suite
        self._save()
        return case

    def add_all_dataset_examples_to_suite(
        self,
        suite_id: str,
        dataset_id: Optional[str] = None,
        only_approved: bool = True,
    ) -> int:
        """Add all examples from the suite's dataset (or given dataset) to the suite. Returns count added."""
        suite = self._test_suites.get(suite_id)
        if not suite:
            return 0
        did = dataset_id or suite.dataset_id
        ds, examples = self.get_dataset_with_examples(did) or (None, [])
        if not examples:
            return 0
        if only_approved:
            from .models import ApprovalStatus
            examples = [e for e in examples if e.status == ApprovalStatus.APPROVED_GOLDEN]
        added = 0
        for ex in examples:
            if any(self._test_cases[c].example_id == ex.id for c in suite.case_ids if self._test_cases.get(c)):
                continue
            if self.add_case_to_suite(suite_id, ex.id) is not None:
                added += 1
        return added

    def get_suite_cases(self, suite_id: str) -> List[TestCase]:
        suite = self._test_suites.get(suite_id)
        if not suite:
            return []
        return [self._test_cases[cid] for cid in suite.case_ids if self._test_cases.get(cid)]
