"""
Dynamic Expression Evaluator for Agent Session State

Enables building evaluation expressions at design time that work with
dynamically called tools in agent sessions.
"""

import re
import json
from typing import Any, Dict, List, Optional, Union
from enum import Enum


class ExpressionType(Enum):
    """Types of expression nodes"""
    PATH = "path"
    FILTER = "filter"
    FUNCTION = "function"
    LITERAL = "literal"
    CONDITIONAL = "conditional"
    OPERATOR = "operator"


class EvaluationExpressionEvaluator:
    """
    Evaluates expressions against agent session state JSON.
    
    Supports:
    - Path expressions: agentLoop.steps[0].name
    - Filter expressions: steps[?name matches /pattern/]
    - Function calls: count(), sum(), avg(), etc.
    - Conditional expressions: if/else
    - String operations: contains(), startsWith(), etc.
    """
    
    def __init__(self, session_state: Dict[str, Any]):
        """
        Initialize evaluator with session state.
        
        Args:
            session_state: The agent session state JSON object
        """
        self.session_state = session_state
        self.agent_loop = session_state.get("agentLoop", {})
        self.steps = self.agent_loop.get("steps", [])
        self.runs = session_state.get("runs", [])
    
    def evaluate(self, expression: str) -> Any:
        """
        Evaluate an expression against the session state.
        
        Args:
            expression: The expression string to evaluate
            
        Returns:
            The result of evaluating the expression
            
        Example:
            evaluator = EvaluationExpressionEvaluator(session_state)
            result = evaluator.evaluate("count(agentLoop.steps[?type == 'ACTION_STEP'])")
        """
        try:
            # Parse and evaluate the expression
            return self._evaluate_expression(expression.strip())
        except Exception as e:
            raise ValueError(f"Error evaluating expression '{expression}': {str(e)}")
    
    def _evaluate_expression(self, expr: str) -> Any:
        """Internal expression evaluation"""
        # Handle function calls first
        if "(" in expr and ")" in expr:
            return self._evaluate_function_call(expr)
        
        # Handle conditional expressions
        if expr.startswith("if"):
            return self._evaluate_conditional(expr)
        
        # Handle path expressions
        if "." in expr or "[" in expr:
            return self._evaluate_path(expr)
        
        # Handle operators
        if any(op in expr for op in ["==", "!=", ">", "<", ">=", "<=", "&&", "||"]):
            return self._evaluate_operator(expr)
        
        # Handle literals
        return self._evaluate_literal(expr)
    
    def _evaluate_path(self, path: str) -> Any:
        """Evaluate a path expression like agentLoop.steps[0].name"""
        parts = self._parse_path(path)
        current = self.session_state
        
        for part in parts:
            if isinstance(part, str):
                # Object property access
                if isinstance(current, dict):
                    current = current.get(part)
                else:
                    return None
            elif isinstance(part, tuple):
                # Array access with filter
                index_or_filter = part[0]
                if isinstance(current, list):
                    if isinstance(index_or_filter, int):
                        # Direct index: [0]
                        current = current[index_or_filter] if index_or_filter < len(current) else None
                    elif isinstance(index_or_filter, dict):
                        # Filter: [?condition]
                        current = self._apply_filter(current, index_or_filter)
                    else:
                        return None
                else:
                    return None
        
        return current
    
    def _parse_path(self, path: str) -> List[Union[str, tuple]]:
        """Parse a path string into parts"""
        parts = []
        current = ""
        i = 0
        
        while i < len(path):
            if path[i] == ".":
                if current:
                    parts.append(current)
                    current = ""
            elif path[i] == "[":
                if current:
                    parts.append(current)
                    current = ""
                # Parse bracket content
                bracket_content, i = self._parse_bracket(path, i)
                parts.append(bracket_content)
            else:
                current += path[i]
            i += 1
        
        if current:
            parts.append(current)
        
        return parts
    
    def _parse_bracket(self, path: str, start: int) -> tuple:
        """Parse bracket content: [0], [?condition], etc."""
        i = start + 1
        content = ""
        
        while i < len(path) and path[i] != "]":
            content += path[i]
            i += 1
        
        # Check if it's a filter
        if content.startswith("?"):
            # Filter expression: [?name == "value"] or [?name matches /pattern/]
            filter_condition = self._parse_filter_condition(content[1:])
            return (filter_condition, i)
        else:
            # Index: [0]
            try:
                index = int(content)
                return (index, i)
            except ValueError:
                raise ValueError(f"Invalid index in path: [{content}]")
    
    def _parse_filter_condition(self, condition: str) -> Dict[str, Any]:
        """Parse a filter condition into a structured format"""
        condition = condition.strip()
        
        # Handle matches operator: name matches /pattern/
        matches_pattern = r'(\w+)\s+matches\s+/([^/]+)/'
        match = re.search(matches_pattern, condition)
        if match:
            return {
                "type": "matches",
                "field": match.group(1),
                "pattern": match.group(2)
            }
        
        # Handle equality: name == "value"
        if "==" in condition:
            field, value = condition.split("==", 1)
            field = field.strip()
            value = value.strip().strip('"\'')
            return {
                "type": "equals",
                "field": field,
                "value": value
            }
        
        # Handle not equals: name != "value"
        if "!=" in condition:
            field, value = condition.split("!=", 1)
            field = field.strip()
            value = value.strip().strip('"\'')
            return {
                "type": "not_equals",
                "field": field,
                "value": value
            }
        
        # Handle has: has(input.recordName)
        if condition.startswith("has("):
            field_path = condition[4:-1]  # Remove "has(" and ")"
            return {
                "type": "has",
                "field_path": field_path
            }
        
        raise ValueError(f"Unsupported filter condition: {condition}")
    
    def _apply_filter(self, array: List[Dict], filter_cond: Dict[str, Any]) -> List[Dict]:
        """Apply a filter condition to an array"""
        if not isinstance(array, list):
            return []
        
        filter_type = filter_cond.get("type")
        
        if filter_type == "matches":
            field = filter_cond.get("field")
            pattern = filter_cond.get("pattern")
            regex = re.compile(pattern)
            return [
                item for item in array
                if isinstance(item, dict) and regex.match(str(item.get(field, "")))
            ]
        
        elif filter_type == "equals":
            field = filter_cond.get("field")
            value = filter_cond.get("value")
            return [
                item for item in array
                if isinstance(item, dict) and str(item.get(field, "")) == value
            ]
        
        elif filter_type == "not_equals":
            field = filter_cond.get("field")
            value = filter_cond.get("value")
            return [
                item for item in array
                if isinstance(item, dict) and str(item.get(field, "")) != value
            ]
        
        elif filter_type == "has":
            field_path = filter_cond.get("field_path")
            return [
                item for item in array
                if isinstance(item, dict) and self._has_path(item, field_path)
            ]
        
        return []
    
    def _has_path(self, obj: Dict, path: str) -> bool:
        """Check if a path exists in an object"""
        parts = path.split(".")
        current = obj
        
        for part in parts:
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return False
        
        return current is not None and current != ""
    
    def _evaluate_function_call(self, expr: str) -> Any:
        """Evaluate a function call like count(...) or sum(...)"""
        # Extract function name and arguments
        match = re.match(r'(\w+)\((.*)\)', expr)
        if not match:
            raise ValueError(f"Invalid function call: {expr}")
        
        func_name = match.group(1)
        args_str = match.group(2)
        
        # Parse arguments (handle nested function calls and complex expressions)
        args = self._parse_function_args(args_str)
        
        # Evaluate arguments
        evaluated_args = [self._evaluate_expression(arg.strip()) for arg in args]
        
        # Call the function
        return self._call_function(func_name, evaluated_args)
    
    def _parse_function_args(self, args_str: str) -> List[str]:
        """Parse function arguments, handling nested calls"""
        args = []
        current = ""
        depth = 0
        
        for char in args_str:
            if char == "(":
                depth += 1
                current += char
            elif char == ")":
                depth -= 1
                current += char
            elif char == "," and depth == 0:
                if current.strip():
                    args.append(current.strip())
                current = ""
            else:
                current += char
        
        if current.strip():
            args.append(current.strip())
        
        return args if args else [args_str]
    
    def _call_function(self, func_name: str, args: List[Any]) -> Any:
        """Call a function with evaluated arguments"""
        if func_name == "count":
            if isinstance(args[0], list):
                return len(args[0])
            return 0
        
        elif func_name == "sum":
            if isinstance(args[0], list) and len(args) > 1:
                # sum(array, field)
                field = args[1]
                return sum(item.get(field, 0) if isinstance(item, dict) else 0 for item in args[0])
            elif isinstance(args[0], list):
                # sum(array) - sum numeric values
                return sum(item if isinstance(item, (int, float)) else 0 for item in args[0])
            return 0
        
        elif func_name == "avg":
            if isinstance(args[0], list) and len(args) > 1:
                # avg(array, field)
                field = args[1]
                values = [item.get(field, 0) if isinstance(item, dict) else 0 for item in args[0]]
            elif isinstance(args[0], list):
                # avg(array)
                values = [item for item in args[0] if isinstance(item, (int, float))]
            else:
                return 0
            
            return sum(values) / len(values) if values else 0
        
        elif func_name == "max":
            if isinstance(args[0], list) and len(args) > 1:
                field = args[1]
                values = [item.get(field, 0) if isinstance(item, dict) else 0 for item in args[0]]
            elif isinstance(args[0], list):
                values = [item for item in args[0] if isinstance(item, (int, float))]
            else:
                return None
            
            return max(values) if values else None
        
        elif func_name == "min":
            if isinstance(args[0], list) and len(args) > 1:
                field = args[1]
                values = [item.get(field, 0) if isinstance(item, dict) else 0 for item in args[0]]
            elif isinstance(args[0], list):
                values = [item for item in args[0] if isinstance(item, (int, float))]
            else:
                return None
            
            return min(values) if values else None
        
        elif func_name == "contains":
            if len(args) < 2:
                return False
            haystack = str(args[0])
            needle = str(args[1])
            return needle in haystack
        
        elif func_name == "startsWith":
            if len(args) < 2:
                return False
            string = str(args[0])
            prefix = str(args[1])
            return string.startswith(prefix)
        
        elif func_name == "endsWith":
            if len(args) < 2:
                return False
            string = str(args[0])
            suffix = str(args[1])
            return string.endswith(suffix)
        
        elif func_name == "jsonPath":
            # Simple JSON path extraction (for nested paths)
            if len(args) < 2:
                return None
            obj = args[0]
            path = args[1].strip('"\'')
            return self._json_path_extract(obj, path)
        
        elif func_name == "jsonExtract":
            # Extract JSON value from string
            if len(args) < 2:
                return None
            json_str = str(args[0])
            try:
                obj = json.loads(json_str)
                path = args[1].strip('"\'')
                return self._json_path_extract(obj, path)
            except:
                return None
        
        else:
            raise ValueError(f"Unknown function: {func_name}")
    
    def _json_path_extract(self, obj: Any, path: str) -> Any:
        """Extract value from object using JSON path notation"""
        # Simple implementation - supports $.field.subfield[0]
        if path.startswith("$."):
            path = path[2:]
        
        parts = path.split(".")
        current = obj
        
        for part in parts:
            if "[" in part:
                # Handle array access: field[0]
                field, index_str = part.split("[", 1)
                index = int(index_str.rstrip("]"))
                if isinstance(current, dict):
                    current = current.get(field)
                if isinstance(current, list) and index < len(current):
                    current = current[index]
                else:
                    return None
            else:
                if isinstance(current, dict):
                    current = current.get(part)
                else:
                    return None
        
        return current
    
    def _evaluate_conditional(self, expr: str) -> Any:
        """Evaluate conditional expression: if (condition) { true_expr } else { false_expr }"""
        # Simple if/else parsing
        match = re.match(r'if\s*\(([^)]+)\)\s*{\s*([^}]+)\s*}\s*else\s*{\s*([^}]+)\s*}', expr)
        if match:
            condition = match.group(1)
            true_expr = match.group(2)
            false_expr = match.group(3)
            
            condition_result = self._evaluate_expression(condition)
            if condition_result:
                return self._evaluate_expression(true_expr)
            else:
                return self._evaluate_expression(false_expr)
        
        raise ValueError(f"Invalid conditional expression: {expr}")
    
    def _evaluate_operator(self, expr: str) -> Any:
        """Evaluate operator expressions: ==, !=, >, <, &&, ||"""
        # Handle && and || first (lower precedence)
        if "&&" in expr:
            parts = expr.split("&&", 1)
            left = self._evaluate_expression(parts[0].strip())
            right = self._evaluate_expression(parts[1].strip())
            return bool(left) and bool(right)
        
        if "||" in expr:
            parts = expr.split("||", 1)
            left = self._evaluate_expression(parts[0].strip())
            right = self._evaluate_expression(parts[1].strip())
            return bool(left) or bool(right)
        
        # Handle comparison operators
        for op in ["!=", "==", ">=", "<=", ">", "<"]:
            if op in expr:
                parts = expr.split(op, 1)
                left = self._evaluate_expression(parts[0].strip())
                right = self._evaluate_expression(parts[1].strip())
                
                if op == "==":
                    return left == right
                elif op == "!=":
                    return left != right
                elif op == ">":
                    return left > right
                elif op == "<":
                    return left < right
                elif op == ">=":
                    return left >= right
                elif op == "<=":
                    return left <= right
        
        return self._evaluate_expression(expr)
    
    def _evaluate_literal(self, expr: str) -> Any:
        """Evaluate a literal value"""
        expr = expr.strip()
        
        # Boolean literals
        if expr.lower() == "true":
            return True
        if expr.lower() == "false":
            return False
        if expr.lower() == "null" or expr == "None":
            return None
        
        # Number literals
        try:
            if "." in expr:
                return float(expr)
            else:
                return int(expr)
        except ValueError:
            pass
        
        # String literals (remove quotes)
        if (expr.startswith('"') and expr.endswith('"')) or \
           (expr.startswith("'") and expr.endswith("'")):
            return expr[1:-1]
        
        return expr


def find_matching_tools(session_state: Dict[str, Any], pattern: str) -> List[str]:
    """
    Find tools matching a pattern in the session state.
    
    Args:
        session_state: The agent session state JSON
        pattern: Pattern to match (supports * wildcards)
        
    Returns:
        List of matching tool names
        
    Example:
        tools = find_matching_tools(session_state, "IdentifyRecord*")
    """
    steps = session_state.get("agentLoop", {}).get("steps", [])
    
    # Convert pattern to regex
    regex_pattern = pattern.replace("*", ".*")
    regex = re.compile(regex_pattern)
    
    matching_tools = []
    for step in steps:
        tool_name = step.get("name", "")
        if regex.match(tool_name):
            matching_tools.append(tool_name)
    
    return matching_tools


# Example usage and tests
if __name__ == "__main__":
    # Example session state (based on the JSON structure shown)
    example_session_state = {
        "runs": [
            {
                "runId": "f5afe1be-f274-4b2c-baf7-56f32f00e3ce",
                "index": 1,
                "topicName": "00TBSingleRecordSummary_16jQZ0000003BTZ",
                "startTimestamp": "2025-12-24T03:30:36.476Z",
                "endTimestamp": "2025-12-24T03:30:38.819Z",
                "durationMs": 2343,
                "messages": [
                    {
                        "message": "Summarize account Acme",
                        "timestamp": "2025-12-24T03:30:38.818Z",
                        "actorRole": "USER",
                        "actorId": "",
                        "type": "Input"
                    },
                    {
                        "message": "Here's the summary for the account Acme...",
                        "timestamp": "2025-12-24T03:30:38.818Z",
                        "actorRole": "AGENT",
                        "actorId": "",
                        "type": "Output"
                    }
                ]
            }
        ],
        "agentLoop": {
            "steps": [
                {
                    "stepId": "574cd4b8-cbd9-49e1-a755-6cc11743a008",
                    "index": 1,
                    "type": "ACTION_STEP",
                    "agentApiName": "",
                    "name": "IdentifyRecordByName_179QZ0000008WCR",
                    "input": '{"recordName":"Acme","objectApiName":"Account"}',
                    "output": '{"searchResults":[{"sObjectInfo":{"apiName":"Account"}}]}',
                    "startTimestamp": "2025-12-24T03:30:30.406Z",
                    "endTimestamp": "2025-12-24T03:30:32.379Z",
                    "durationMs": 1973
                },
                {
                    "stepId": "e63b6ced-2de1-49b6-b3fc-8b14d0ca2a54",
                    "index": 2,
                    "type": "ACTION_STEP",
                    "agentApiName": "",
                    "name": "GetRecordDetails_179QZ0000008WCR",
                    "input": '{"recordId":"001XX000003DVe0YAG"}',
                    "output": '{"record":{"Name":"Acme Corp","Industry":"Technology"}}',
                    "startTimestamp": "2025-12-24T03:30:32.500Z",
                    "endTimestamp": "2025-12-24T03:30:34.200Z",
                    "durationMs": 1700
                }
            ]
        }
    }
    
    # Initialize evaluator
    evaluator = EvaluationExpressionEvaluator(example_session_state)
    
    # Example expressions
    expressions = [
        # Count action steps
        "count(agentLoop.steps[?type == 'ACTION_STEP'])",
        
        # Check if IdentifyRecord tool was called
        "count(agentLoop.steps[?name matches /^IdentifyRecord/]) > 0",
        
        # Get first step name
        "agentLoop.steps[0].name",
        
        # Average duration of action steps
        "avg(agentLoop.steps[?type == 'ACTION_STEP'], durationMs)",
        
        # Check if record name was provided (requires parsing JSON string)
        "contains(agentLoop.steps[?name matches /^IdentifyRecord/][0].input, 'Acme')",
    ]
    
    print("Expression Evaluation Examples:")
    print("=" * 60)
    
    for expr in expressions:
        try:
            result = evaluator.evaluate(expr)
            print(f"\nExpression: {expr}")
            print(f"Result: {result}")
        except Exception as e:
            print(f"\nExpression: {expr}")
            print(f"Error: {e}")
    
    # Find matching tools
    print("\n\nTool Pattern Matching:")
    print("=" * 60)
    patterns = ["IdentifyRecord*", "*Record*", "Get*"]
    
    for pattern in patterns:
        tools = find_matching_tools(example_session_state, pattern)
        print(f"\nPattern: {pattern}")
        print(f"Matching tools: {tools}")

