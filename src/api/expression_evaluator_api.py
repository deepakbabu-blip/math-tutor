"""
API endpoints for dynamic expression evaluation
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import json

from ..evals.dynamic_expression_evaluator import (
    EvaluationExpressionEvaluator,
    find_matching_tools
)

router = APIRouter(prefix="/api/evaluations/expressions", tags=["evaluations"])


class ExpressionRequest(BaseModel):
    """Request model for expression evaluation"""
    expression: str
    session_state: Dict[str, Any]


class ExpressionResponse(BaseModel):
    """Response model for expression evaluation"""
    result: Any
    success: bool
    error: Optional[str] = None
    expression: Optional[str] = None


class ToolPatternRequest(BaseModel):
    """Request model for tool pattern matching"""
    pattern: str
    session_state: Dict[str, Any]


class ToolPatternResponse(BaseModel):
    """Response model for tool pattern matching"""
    matching_tools: List[str]
    count: int
    pattern: str


class ExpressionTemplate(BaseModel):
    """Expression template model"""
    name: str
    expression: str
    parameters: List[str]
    description: str
    example: Optional[str] = None


@router.post("/evaluate", response_model=ExpressionResponse)
async def evaluate_expression(request: ExpressionRequest):
    """
    Evaluate an expression against session state.
    
    Example:
    ```json
    {
      "expression": "count(agentLoop.steps[?type == 'ACTION_STEP'])",
      "session_state": { ... }
    }
    ```
    """
    try:
        evaluator = EvaluationExpressionEvaluator(request.session_state)
        result = evaluator.evaluate(request.expression)
        
        return ExpressionResponse(
            result=result,
            success=True,
            expression=request.expression
        )
    except Exception as e:
        return ExpressionResponse(
            result=None,
            success=False,
            error=str(e),
            expression=request.expression
        )


@router.post("/tools/match", response_model=ToolPatternResponse)
async def match_tools(request: ToolPatternRequest):
    """
    Find tools matching a pattern in session state.
    
    Example:
    ```json
    {
      "pattern": "IdentifyRecord*",
      "session_state": { ... }
    }
    ```
    """
    try:
        matching_tools = find_matching_tools(
            request.session_state,
            request.pattern
        )
        
        return ToolPatternResponse(
            matching_tools=matching_tools,
            count=len(matching_tools),
            pattern=request.pattern
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/templates", response_model=List[ExpressionTemplate])
async def get_expression_templates():
    """
    Get pre-built expression templates for common evaluation patterns.
    """
    return [
        ExpressionTemplate(
            name="Tool Called Check",
            expression="count(agentLoop.steps[?name == '{toolName}']) > 0",
            parameters=["toolName"],
            description="Check if a specific tool was called",
            example="count(agentLoop.steps[?name == 'IdentifyRecordByName_179QZ0000008WCR']) > 0"
        ),
        ExpressionTemplate(
            name="Tool Pattern Match",
            expression="count(agentLoop.steps[?name matches /{pattern}/]) > 0",
            parameters=["pattern"],
            description="Check if any tool matching a pattern was called",
            example="count(agentLoop.steps[?name matches /^IdentifyRecord/]) > 0"
        ),
        ExpressionTemplate(
            name="Tool Output Check",
            expression="agentLoop.steps[?name == '{toolName}'][0].output.{fieldPath} == '{expectedValue}'",
            parameters=["toolName", "fieldPath", "expectedValue"],
            description="Check if tool output matches expected value",
            example="agentLoop.steps[?name == 'IdentifyRecordByName_179QZ0000008WCR'][0].output.searchResults.length > 0"
        ),
        ExpressionTemplate(
            name="Tool Input Check",
            expression="contains(agentLoop.steps[?name == '{toolName}'][0].input, '{expectedValue}')",
            parameters=["toolName", "expectedValue"],
            description="Check if tool input contains expected value",
            example="contains(agentLoop.steps[?name == 'IdentifyRecordByName_179QZ0000008WCR'][0].input, 'Acme')"
        ),
        ExpressionTemplate(
            name="Average Tool Duration",
            expression="avg(agentLoop.steps[?type == 'ACTION_STEP'], durationMs) < {maxDuration}",
            parameters=["maxDuration"],
            description="Check if average tool execution time is below threshold",
            example="avg(agentLoop.steps[?type == 'ACTION_STEP'], durationMs) < 2000"
        ),
        ExpressionTemplate(
            name="Tool Count Check",
            expression="count(agentLoop.steps[?type == 'ACTION_STEP']) >= {minCount}",
            parameters=["minCount"],
            description="Check if minimum number of tools were called",
            example="count(agentLoop.steps[?type == 'ACTION_STEP']) >= 1"
        ),
        ExpressionTemplate(
            name="Tool Output Array Length",
            expression="agentLoop.steps[?name matches /{pattern}/][0].output.{arrayField}.length > {minLength}",
            parameters=["pattern", "arrayField", "minLength"],
            description="Check if tool output array has minimum length",
            example="agentLoop.steps[?name matches /^IdentifyRecord/][0].output.searchResults.length > 0"
        ),
        ExpressionTemplate(
            name="Conditional Tool Check",
            expression="if (count(agentLoop.steps[?name matches /{pattern}/]) > 0) {{ agentLoop.steps[?name matches /{pattern}/][0].output.{field} }} else {{ null }}",
            parameters=["pattern", "field"],
            description="Conditionally access tool output if tool was called",
            example="if (count(agentLoop.steps[?name matches /^IdentifyRecord/]) > 0) { agentLoop.steps[?name matches /^IdentifyRecord/][0].output.searchResults } else { null }"
        ),
    ]


@router.post("/validate", response_model=ExpressionResponse)
async def validate_expression(request: ExpressionRequest):
    """
    Validate expression syntax without full evaluation.
    Returns a simplified result to check if expression is valid.
    """
    try:
        evaluator = EvaluationExpressionEvaluator(request.session_state)
        # Try to parse the expression (this will raise an error if invalid)
        result = evaluator.evaluate(request.expression)
        
        return ExpressionResponse(
            result={"valid": True, "preview": result},
            success=True,
            expression=request.expression
        )
    except Exception as e:
        return ExpressionResponse(
            result={"valid": False},
            success=False,
            error=str(e),
            expression=request.expression
        )


@router.post("/preview", response_model=ExpressionResponse)
async def preview_expression(request: ExpressionRequest):
    """
    Preview expression result on sample session state.
    Similar to evaluate but with additional formatting for UI display.
    """
    try:
        evaluator = EvaluationExpressionEvaluator(request.session_state)
        result = evaluator.evaluate(request.expression)
        
        # Format result for display
        formatted_result = {
            "value": result,
            "type": type(result).__name__,
            "formatted": str(result)
        }
        
        return ExpressionResponse(
            result=formatted_result,
            success=True,
            expression=request.expression
        )
    except Exception as e:
        return ExpressionResponse(
            result=None,
            success=False,
            error=str(e),
            expression=request.expression
        )

