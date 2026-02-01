"""Tools for the Math Tutor agent"""

import re
from typing import Dict, Any, List
from langchain_core.tools import tool


@tool
def math_check(expression: str) -> Dict[str, Any]:
    """Checks a math expression or student answer and returns the correct result with steps.
    
    Args:
        expression: Math expression to evaluate, e.g. '3/4 + 1/2' or '5/4'
        
    Returns:
        Dictionary with 'result' (string) and 'steps' (list of strings)
    """
    try:
        # Clean the expression
        expr = expression.strip()
        
        # Handle fractions
        if '/' in expr:
            # Parse fractions like "3/4 + 1/2"
            # This is a simplified parser - in production, use a proper math parser
            parts = re.split(r'([+\-*/])', expr)
            parts = [p.strip() for p in parts if p.strip()]
            
            if len(parts) >= 3:
                # Simple fraction addition/subtraction
                if '+' in parts or '-' in parts:
                    # Find fractions
                    fractions = []
                    operators = []
                    for i, part in enumerate(parts):
                        if part in ['+', '-', '*', '/']:
                            operators.append(part)
                        elif '/' in part:
                            num, den = map(int, part.split('/'))
                            fractions.append((num, den))
                    
                    if len(fractions) == 2 and len(operators) == 1:
                        op = operators[0]
                        (n1, d1), (n2, d2) = fractions
                        
                        if op == '+':
                            # Find common denominator
                            lcm = d1 * d2 // _gcd(d1, d2)
                            new_n1 = n1 * (lcm // d1)
                            new_n2 = n2 * (lcm // d2)
                            result_num = new_n1 + new_n2
                            result_den = lcm
                            
                            # Simplify
                            g = _gcd(result_num, result_den)
                            result_num //= g
                            result_den //= g
                            
                            steps = [
                                f"Step 1: Find common denominator of {d1} and {d2}",
                                f"Step 2: Common denominator is {lcm}",
                                f"Step 3: Convert {n1}/{d1} to {new_n1}/{lcm}",
                                f"Step 4: Convert {n2}/{d2} to {new_n2}/{lcm}",
                                f"Step 5: Add numerators: {new_n1} + {new_n2} = {result_num}",
                                f"Step 6: Result: {result_num}/{result_den}"
                            ]
                            
                            if result_den == 1:
                                result = str(result_num)
                            else:
                                result = f"{result_num}/{result_den}"
                            
                            return {
                                "result": result,
                                "steps": steps
                            }
                        elif op == '-':
                            lcm = d1 * d2 // _gcd(d1, d2)
                            new_n1 = n1 * (lcm // d1)
                            new_n2 = n2 * (lcm // d2)
                            result_num = new_n1 - new_n2
                            result_den = lcm
                            
                            g = _gcd(abs(result_num), result_den)
                            result_num //= g
                            result_den //= g
                            
                            steps = [
                                f"Step 1: Find common denominator of {d1} and {d2}",
                                f"Step 2: Common denominator is {lcm}",
                                f"Step 3: Convert {n1}/{d1} to {new_n1}/{lcm}",
                                f"Step 4: Convert {n2}/{d2} to {new_n2}/{lcm}",
                                f"Step 5: Subtract numerators: {new_n1} - {new_n2} = {result_num}",
                                f"Step 6: Result: {result_num}/{result_den}"
                            ]
                            
                            if result_den == 1:
                                result = str(result_num)
                            else:
                                result = f"{result_num}/{result_den}"
                            
                            return {
                                "result": result,
                                "steps": steps
                            }
        
        # Try evaluating as Python expression (for simple cases like 1+2, 5*3, etc.)
        # Remove all spaces and check if it's a safe expression
        safe_expr = expr.replace(' ', '').replace('=', '').strip()
        
        # Handle simple arithmetic: numbers and basic operators
        if re.match(r'^[0-9+\-*/().]+$', safe_expr):
            try:
                # Use eval for simple arithmetic (safe because we've validated the pattern)
                result_value = eval(safe_expr)
                
                # Format result
                if isinstance(result_value, float):
                    # Check if it's a whole number
                    if result_value.is_integer():
                        result = str(int(result_value))
                    else:
                        # Round to reasonable precision
                        result = str(round(result_value, 6)).rstrip('0').rstrip('.')
                else:
                    result = str(result_value)
                
                # Create step-by-step explanation for simple arithmetic
                steps = []
                if '+' in safe_expr:
                    parts = safe_expr.split('+')
                    if len(parts) == 2:
                        try:
                            a, b = int(parts[0]), int(parts[1])
                            steps = [
                                f"Step 1: We have {a} + {b}",
                                f"Step 2: Add the numbers: {a} + {b} = {result}"
                            ]
                        except:
                            steps = [f"Evaluated: {expr} = {result}"]
                elif '-' in safe_expr:
                    parts = safe_expr.split('-')
                    if len(parts) == 2:
                        try:
                            a, b = int(parts[0]), int(parts[1])
                            steps = [
                                f"Step 1: We have {a} - {b}",
                                f"Step 2: Subtract: {a} - {b} = {result}"
                            ]
                        except:
                            steps = [f"Evaluated: {expr} = {result}"]
                elif '*' in safe_expr:
                    parts = safe_expr.split('*')
                    if len(parts) == 2:
                        try:
                            a, b = int(parts[0]), int(parts[1])
                            steps = [
                                f"Step 1: We have {a} × {b}",
                                f"Step 2: Multiply: {a} × {b} = {result}"
                            ]
                        except:
                            steps = [f"Evaluated: {expr} = {result}"]
                else:
                    steps = [f"Evaluated: {expr} = {result}"]
                
                return {
                    "result": result,
                    "steps": steps
                }
            except Exception as e:
                # If eval fails, continue to fallback
                pass
        
        # Fallback: return the expression as-is with a note
        return {
            "result": expr,
            "steps": [f"Expression: {expr}"]
        }
        
    except Exception as e:
        return {
            "result": "error",
            "steps": [f"Error evaluating expression: {str(e)}"]
        }


def _gcd(a: int, b: int) -> int:
    """Calculate greatest common divisor"""
    while b:
        a, b = b, a % b
    return a


@tool
def generate_practice_problem(topic: str, difficulty: str) -> Dict[str, Any]:
    """Generates a grade-appropriate math practice problem for high school students.
    
    Args:
        topic: Math topic - one of "fractions", "ratios", "integers", "algebra", "geometry", 
               "trigonometry", "precalc_functions", "precalc_logarithms", "calculus_derivatives", 
               "calculus_integrals", "calculus_limits"
        difficulty: Difficulty level - one of "easy", "medium", "hard"
        
    Returns:
        Dictionary with 'problem' (string) and 'answer' (string)
    """
    import random
    import math
    
    if topic == "fractions":
        if difficulty == "easy":
            # Simple fraction addition with common denominators
            den = random.choice([4, 5, 8, 10])
            n1 = random.randint(1, den - 1)
            n2 = random.randint(1, den - 1)
            problem = f"What is {n1}/{den} + {n2}/{den}?"
            answer = f"{(n1 + n2)}/{den}"
        else:  # medium
            # Fraction addition with different denominators
            d1, d2 = random.choice([(2, 4), (3, 6), (2, 3), (3, 4), (2, 5)])
            n1 = random.randint(1, d1 - 1)
            n2 = random.randint(1, d2 - 1)
            problem = f"What is {n1}/{d1} + {n2}/{d2}?"
            # Calculate answer
            lcm = d1 * d2 // _gcd(d1, d2)
            new_n1 = n1 * (lcm // d1)
            new_n2 = n2 * (lcm // d2)
            result_num = new_n1 + new_n2
            result_den = lcm
            g = _gcd(result_num, result_den)
            result_num //= g
            result_den //= g
            if result_den == 1:
                answer = str(result_num)
            else:
                answer = f"{result_num}/{result_den}"
    
    elif topic == "ratios":
        if difficulty == "easy":
            a = random.randint(2, 10)
            b = random.randint(2, 10)
            problem = f"If there are {a} apples and {b} oranges, what is the ratio of apples to oranges?"
            answer = f"{a}:{b}"
        else:  # medium
            a = random.randint(2, 10)
            b = random.randint(2, 10)
            c = random.randint(2, 10)
            problem = f"If the ratio of apples to oranges is {a}:{b}, and there are {c * a} apples, how many oranges are there?"
            answer = str(c * b)
    
    elif topic == "integers":
        if difficulty == "easy":
            a = random.randint(-20, 20)
            b = random.randint(1, 20)
            op = random.choice(['+', '-'])
            if op == '+':
                problem = f"What is {a} + {b}?"
                answer = str(a + b)
            else:
                problem = f"What is {a} - {b}?"
                answer = str(a - b)
        else:  # medium
            a = random.randint(-20, 20)
            b = random.randint(-20, 20)
            op = random.choice(['+', '-'])
            if op == '+':
                problem = f"What is {a} + {b}?"
                answer = str(a + b)
            else:
                problem = f"What is {a} - {b}?"
                answer = str(a - b)
    
    elif topic == "algebra":
        if difficulty == "easy":
            a = random.randint(1, 10)
            b = random.randint(1, 10)
            c = a + b
            problem = f"Solve for x: {a}x + {b} = {c}"
            answer = "1"
        elif difficulty == "medium":
            a = random.randint(1, 5)
            b = random.randint(1, 10)
            c = random.randint(1, 10)
            problem = f"Solve for x: {a}x + {b} = {c}"
            if (c - b) % a == 0:
                answer = str((c - b) // a)
            else:
                answer = f"{(c - b) / a}"
        else:  # hard
            a, b, c = random.randint(1, 5), random.randint(1, 10), random.randint(1, 10)
            problem = f"Solve the quadratic equation: {a}x² + {b}x + {c} = 0"
            # Simplified - in practice, use quadratic formula
            answer = "Use quadratic formula: x = (-b ± √(b²-4ac)) / 2a"
    
    elif topic == "geometry":
        if difficulty == "easy":
            side = random.randint(3, 10)
            problem = f"Find the area of a square with side length {side}."
            answer = str(side * side)
        elif difficulty == "medium":
            r = random.randint(2, 10)
            problem = f"Find the area of a circle with radius {r}."
            answer = f"{math.pi * r * r:.2f}"
        else:  # hard
            a, b = random.randint(3, 10), random.randint(3, 10)
            problem = f"Find the area of a triangle with base {a} and height {b}."
            answer = str((a * b) / 2)
    
    elif topic == "trigonometry":
        if difficulty == "easy":
            angle = random.choice([0, 30, 45, 60, 90])
            func = random.choice(["sin", "cos", "tan"])
            problem = f"Find {func}({angle}°)."
            if func == "sin":
                answers = {0: "0", 30: "1/2", 45: "√2/2", 60: "√3/2", 90: "1"}
            elif func == "cos":
                answers = {0: "1", 30: "√3/2", 45: "√2/2", 60: "1/2", 90: "0"}
            else:  # tan
                answers = {0: "0", 30: "√3/3", 45: "1", 60: "√3", 90: "undefined"}
            answer = answers.get(angle, "N/A")
        else:
            problem = "Find sin(30°) + cos(60°)."
            answer = "1/2 + 1/2 = 1"
    
    elif topic == "precalc_functions":
        if difficulty == "easy":
            problem = "If f(x) = 2x + 3, find f(5)."
            answer = "13"
        elif difficulty == "medium":
            problem = "If f(x) = x² - 4, find f(-2)."
            answer = "0"
        else:
            problem = "Find the inverse of f(x) = 2x + 3."
            answer = "f⁻¹(x) = (x - 3) / 2"
    
    elif topic == "precalc_logarithms":
        if difficulty == "easy":
            problem = "Evaluate log₁₀(100)."
            answer = "2"
        elif difficulty == "medium":
            problem = "Solve for x: log₂(x) = 4."
            answer = "16"
        else:
            problem = "Simplify: ln(e³)."
            answer = "3"
    
    elif topic == "calculus_derivatives":
        if difficulty == "easy":
            problem = "Find the derivative of f(x) = x³."
            answer = "f'(x) = 3x²"
        elif difficulty == "medium":
            problem = "Find the derivative of f(x) = 2x² + 3x - 5."
            answer = "f'(x) = 4x + 3"
        else:
            problem = "Find the derivative of f(x) = x² · e^x using the product rule."
            answer = "f'(x) = 2x·e^x + x²·e^x = e^x(2x + x²)"
    
    elif topic == "calculus_integrals":
        if difficulty == "easy":
            problem = "Evaluate ∫ 2x dx."
            answer = "x² + C"
        elif difficulty == "medium":
            problem = "Evaluate ∫ (3x² + 2x) dx."
            answer = "x³ + x² + C"
        else:
            problem = "Evaluate ∫ e^x dx."
            answer = "e^x + C"
    
    elif topic == "calculus_limits":
        if difficulty == "easy":
            problem = "Find lim(x→2) (x + 3)."
            answer = "5"
        elif difficulty == "medium":
            problem = "Find lim(x→0) (sin(x) / x)."
            answer = "1"
        else:
            problem = "Find lim(x→∞) (1 / x)."
            answer = "0"
    
    else:  # general or unknown topic
        problem = "What is 15 + 27?"
        answer = "42"
    
    return {
        "problem": problem,
        "answer": answer
    }

