"""
Shared dataset and test suite models for ADLC.

Unified concepts:
- DatasetExample: a single input + expected output/criteria (from Builder or Observability).
- GoldenDataset: named collection of approved examples (what good looks like).
- TestCase: reference to an example + optional overrides (for regression).
- TestSuite: named set of test cases for regression runs.
- Personas: developer/QA (build, run, fix) vs SME (define good, approve, promote).
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class SourceType(str, Enum):
    """Where the example originated."""
    BUILDER = "builder"           # Unit test in Agent Builder
    OBSERVABILITY = "observability"  # Prod session promoted from Observability
    MANUAL = "manual"            # Manually added (e.g. SME-curated)


class PersonaType(str, Enum):
    """Who contributed or approved."""
    DEVELOPER = "developer"
    QA = "qa"
    SME = "sme"                  # Subject matter expert / business owner


class ApprovalStatus(str, Enum):
    """Example lifecycle for collaboration."""
    DRAFT = "draft"              # Just added, not yet proposed
    PROPOSED = "proposed"        # Proposed as golden (e.g. by dev)
    APPROVED_GOLDEN = "approved_golden"  # SME approved as golden
    REJECTED = "rejected"


class ExampleCriteria(BaseModel):
    """What good looks like - can be rule-based or LLM-based."""
    description: str = Field(..., description="Human-readable criteria (e.g. 'Response must include correct answer')")
    type: str = Field(default="rule", description="rule | llm_judge | exact_match")
    config: Optional[Dict[str, Any]] = Field(default=None, description="Criteria-specific config")


class DatasetExample(BaseModel):
    """A single example: input + expected output or criteria."""
    id: str
    agent_id: str = Field(..., description="Agent this example belongs to")
    dataset_id: str = Field(..., description="Parent golden dataset id")
    # Input (agent-specific; e.g. user message, or state snapshot)
    input_payload: Dict[str, Any] = Field(..., description="Input to the agent (e.g. messages, topic)")
    # Expected output: either exact expected or criteria
    expected_output: Optional[Dict[str, Any]] = Field(None, description="Exact expected output for exact_match")
    criteria: Optional[ExampleCriteria] = Field(None, description="What good looks like (SME-defined)")
    # Provenance
    source: SourceType = SourceType.MANUAL
    source_trace_id: Optional[str] = Field(None, description="Observability trace/session id if from prod")
    source_unit_test_id: Optional[str] = Field(None, description="Builder unit test id if from builder")
    added_by: PersonaType = PersonaType.DEVELOPER
    added_at: datetime = Field(default_factory=datetime.utcnow)
    # Collaboration
    status: ApprovalStatus = ApprovalStatus.DRAFT
    proposed_by: Optional[PersonaType] = None
    approved_by: Optional[PersonaType] = None
    approved_at: Optional[datetime] = None
    notes: Optional[str] = None


class GoldenDataset(BaseModel):
    """Named collection of examples (golden or working set)."""
    id: str
    name: str = Field(..., description="Display name (e.g. 'Math Tutor - Correct answers')")
    agent_id: str = Field(..., description="Agent this dataset is for")
    description: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    created_by: PersonaType = PersonaType.DEVELOPER
    example_ids: List[str] = Field(default_factory=list, description="Ordered list of example ids")


class TestCase(BaseModel):
    """A single test case in a suite (references a dataset example)."""
    id: str
    suite_id: str
    example_id: str = Field(..., description="Reference to DatasetExample")
    timeout_seconds: Optional[float] = Field(None, description="Override timeout for this case")
    enabled: bool = True


class TestSuite(BaseModel):
    """Named set of test cases for regression."""
    id: str
    name: str = Field(..., description="e.g. 'Math Tutor Regression - v1'")
    agent_id: str = Field(..., description="Agent under test")
    dataset_id: str = Field(..., description="Golden dataset this suite is based on")
    description: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    created_by: PersonaType = PersonaType.DEVELOPER
    case_ids: List[str] = Field(default_factory=list, description="Ordered TestCase ids")
    default_timeout_seconds: float = 60.0


class TestRunResult(BaseModel):
    """Result of running one test case."""
    case_id: str
    example_id: str
    passed: bool
    actual_output: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    duration_seconds: Optional[float] = None
    criteria_results: Optional[Dict[str, Any]] = None


class TestSuiteRunResult(BaseModel):
    """Result of running a full test suite."""
    run_id: str
    suite_id: str
    agent_id: str
    started_at: datetime = Field(default_factory=datetime.utcnow)
    finished_at: Optional[datetime] = None
    total: int = 0
    passed: int = 0
    failed: int = 0
    results: List[TestRunResult] = Field(default_factory=list)
