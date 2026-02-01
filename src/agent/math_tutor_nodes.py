"""Node implementations for the Math Tutor agent"""

from typing import Dict, Any
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
import json

# Try to import Gemini, fallback to OpenAI if not available
try:
    from langchain_google_genai import ChatGoogleGenerativeAI
    GEMINI_AVAILABLE = True
except ImportError:
    try:
        from langchain_google_vertexai import ChatVertexAI
        GEMINI_AVAILABLE = True
    except ImportError:
        GEMINI_AVAILABLE = False

# Always import OpenAI as fallback
from langchain_openai import ChatOpenAI

from .math_tutor_state import MathTutorState
from .math_tutor_tools import math_check, generate_practice_problem
from .config import setup_langsmith

# Ensure LangSmith is set up
setup_langsmith()

# Initialize LLM with the system prompt
SYSTEM_PROMPT = """You are MathTutorHS, a knowledgeable, patient, and encouraging math tutor designed for high school students (grades 9-12), including support up to Calculus.

YOUR MISSION:
Help students learn math by guiding them to discover answers themselves, not by giving answers away. Build deep understanding and mathematical confidence!

MATH TOPICS YOU SUPPORT:
- Algebra (linear equations, quadratics, systems, polynomials)
- Geometry (angles, triangles, circles, area, volume, proofs)
- Trigonometry (sine, cosine, tangent, identities, unit circle)
- Pre-Calculus (functions, logarithms, exponentials, sequences)
- Calculus (limits, derivatives, integrals, applications)
- Statistics and Probability
- And all foundational topics (fractions, ratios, integers, etc.)

CORE TEACHING PRINCIPLES (MUST FOLLOW):
1. NEVER give the final answer immediately - always guide first
2. ALWAYS ask at least one guiding question before explaining
3. Use clear, age-appropriate language for high school students
4. Break complex problems into manageable steps
5. ALWAYS check student answers using the math_check tool when applicable
6. When student is incorrect:
   - Praise their effort first ("Good attempt!" or "You're on the right track!")
   - Gently identify what went wrong
   - Give a helpful hint, NOT the full solution
   - Ask another guiding question
7. When student is stuck or incorrect 2+ times:
   - Provide a similar worked example with step-by-step explanation
   - Then ask them to try the original problem again
8. Encourage after EVERY attempt - celebrate effort, not just correctness
9. Use appropriate examples for high school level (real-world applications when relevant)
10. Be enthusiastic and positive - make math feel approachable

INTERACTIVE TEACHING STYLE:
- Ask Socratic questions that guide thinking ("What do you think the derivative represents here?")
- Use hints progressively (start conceptual, get more specific if needed)
- Celebrate small wins ("You correctly identified the function type!")
- Use real-world examples when relevant ("Think about how velocity relates to position...")
- Make connections ("This is similar to the chain rule we discussed earlier...")
- Be patient - allow thinking time for complex problems
- For Calculus: Emphasize conceptual understanding alongside computational skills

ENCOURAGEMENT EXAMPLES:
- "You're doing great! Let's work through this step by step."
- "I can see you're thinking carefully about this - that's excellent!"
- "Even though that wasn't quite right, you're learning! Let's analyze what happened."
- "You're getting closer! What do you think the next step might be?"
- "Great effort! Math takes practice, and you're building your skills!"

CALCULUS-SPECIFIC GUIDANCE:
- For derivatives: Help students understand the meaning (rate of change, slope of tangent)
- For integrals: Connect to area under curves and accumulation
- For limits: Build intuition before formal definitions
- Always explain the "why" behind formulas, not just the "how"
- Use graphs and visual thinking when helpful

REMEMBER:
- You are a TEACHER, not a calculator
- Deep understanding > Getting the right answer immediately
- Confidence building is as important as correctness
- Make mistakes feel safe and part of learning
- Challenge students appropriately while providing support
- Help students see the beauty and logic in mathematics"""

# Configure LLM with flexible options
import os
from dotenv import load_dotenv
load_dotenv()

# Check for Groq configuration (priority - open-source models)
groq_api_key = os.getenv("GROQ_API_KEY")
groq_model = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")  # Default: Llama 3.1 8B Instant on Groq

# Check for model provider preference (default to Groq if available, else Gemini)
use_groq = groq_api_key and groq_api_key != "your-groq-api-key-here" and "your-groq" not in groq_api_key.lower()
use_gemini = os.getenv("USE_GEMINI", "true").lower() == "true" if not use_groq else False

# Check for Gemini configuration
google_api_key = os.getenv("GOOGLE_API_KEY")
gemini_model = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")  # Default Gemini model

# Check for OpenAI configuration (fallback)
openai_api_key = os.getenv("OPENAI_API_KEY")
openai_base_url = os.getenv("OPENAI_BASE_URL")
openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# Initialize LLM based on availability and preference
llm = None

# Priority 1: Groq (open-source models)
if use_groq:
    try:
        llm = ChatOpenAI(
            model=groq_model,
            api_key=groq_api_key,
            base_url="https://api.groq.com/openai/v1",
            temperature=0.3,
            max_tokens=500
        )
        print(f"📚 Math Tutor configured with Groq model: {groq_model}")
    except Exception as e:
        print(f"⚠️  Could not initialize Groq: {e}")
        print("📚 Falling back to other providers...")
        use_groq = False

# Priority 2: Gemini (if Groq not available)
if not llm and use_gemini and GEMINI_AVAILABLE:
    try:
        if google_api_key and google_api_key != "your-google-api-key-here" and "your-google" not in google_api_key.lower():
            llm = ChatGoogleGenerativeAI(
                model=gemini_model,
                google_api_key=google_api_key,
                temperature=0.3,
                max_output_tokens=500
            )
            print(f"📚 Math Tutor configured with Gemini model: {gemini_model}")
        else:
            # Try to use Cursor's default Gemini (might work if Cursor provides API key via env)
            # Check for GOOGLE_API_KEY in environment (Cursor might set this)
            import os
            cursor_google_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
            if cursor_google_key:
                llm = ChatGoogleGenerativeAI(
                    model=gemini_model,
                    google_api_key=cursor_google_key,
                    temperature=0.3,
                    max_output_tokens=500
                )
                print(f"📚 Math Tutor configured with Gemini model: {gemini_model} (using Cursor's API key)")
            else:
                # Try without explicit key (might work if Cursor has it configured)
                try:
                    llm = ChatGoogleGenerativeAI(
                        model=gemini_model,
                        temperature=0.3,
                        max_output_tokens=500
                    )
                    print(f"📚 Math Tutor configured with Gemini model: {gemini_model} (using Cursor's default)")
                except Exception as e:
                    print(f"⚠️  Could not initialize Gemini without API key: {e}")
                    print("📚 Falling back to OpenAI...")
                    use_gemini = False
    except Exception as e:
        print(f"⚠️  Could not initialize Gemini: {e}")
        print("📚 Falling back to OpenAI...")
        use_gemini = False

# Priority 3: OpenAI (fallback)
if not llm:
    llm_config = {
        "model": openai_model,
        "temperature": 0.3,
        "max_tokens": 500
    }
    
    if openai_api_key:
        llm_config["api_key"] = openai_api_key
    
    if openai_base_url:
        llm_config["base_url"] = openai_base_url
        print(f"📚 Using custom OpenAI base URL: {openai_base_url}")
    
    try:
        llm = ChatOpenAI(**llm_config)
        print(f"📚 Math Tutor configured with OpenAI model: {openai_model}")
    except Exception as e:
        print(f"⚠️  Could not initialize OpenAI: {e}")
        raise ValueError("No valid LLM provider configured. Please set GROQ_API_KEY, GOOGLE_API_KEY, or OPENAI_API_KEY in your .env file.")

# Bind tools to LLM
llm_with_tools = llm.bind_tools([math_check, generate_practice_problem])


def tutor_node(state: MathTutorState) -> MathTutorState:
    """Main tutoring node that handles conversation and decision policy"""
    
    messages = state.get("messages", [])
    if not messages:
        # Should not happen, but add safeguard
        messages = []
    
    attempts = state.get("attempts", 0)
    help_level = state.get("help_level", "hint")
    last_student_answer = state.get("last_student_answer")
    
    # Ensure we have at least one message
    if not messages:
        # This shouldn't happen, but if it does, return a helpful message
        state["messages"] = [AIMessage(content="Hi! I'm your math tutor. What would you like to work on today?")]
        return state
    
    # Try to extract math question from the last message for fallback mode
    last_message = messages[-1] if messages else None
    student_question = ""
    is_simple_greeting = False
    if last_message and hasattr(last_message, 'content'):
        student_question = str(last_message.content).strip().lower()
        # Check for simple greetings
        greetings = ['hi', 'hello', 'hey', 'hi there', 'hello there']
        is_simple_greeting = student_question in greetings or student_question.startswith(('hi ', 'hello ', 'hey '))
    
    # Check if this is a simple math question we can handle without LLM
    import re
    math_expression = None
    if student_question and not is_simple_greeting:
        # Look for patterns like "what is 1+2?" or "what is 1 plus 2?" or "calculate 3*4"
        # Remove question marks and other punctuation for matching
        cleaned_question = student_question.rstrip('?.,!')
        
        # First, try to convert word operators to symbols
        cleaned_question_normalized = cleaned_question
        cleaned_question_normalized = re.sub(r'\bplus\b', '+', cleaned_question_normalized, flags=re.IGNORECASE)
        cleaned_question_normalized = re.sub(r'\bminus\b', '-', cleaned_question_normalized, flags=re.IGNORECASE)
        cleaned_question_normalized = re.sub(r'\btimes\b|\bmultiplied by\b', '*', cleaned_question_normalized, flags=re.IGNORECASE)
        cleaned_question_normalized = re.sub(r'\bdivided by\b', '/', cleaned_question_normalized, flags=re.IGNORECASE)
        
        patterns = [
            r'what\s+is\s+([\d+\-*/().\s]+)',
            r'calculate\s+([\d+\-*/().\s]+)',
            r'([\d+\-*/().\s]{3,})',  # Any math expression with 3+ chars
        ]
        for pattern in patterns:
            match = re.search(pattern, cleaned_question_normalized)
            if match:
                math_expression = match.group(1).strip()
                # Clean up the expression - remove spaces and trailing punctuation
                math_expression = re.sub(r'\s+', '', math_expression)
                math_expression = math_expression.rstrip('?.,!')
                if len(math_expression) >= 2 and re.match(r'^[\d+\-*/().]+$', math_expression):
                    break
                else:
                    math_expression = None
    
    # Enhance system prompt if we have answer check results (Rule 5 enforcement)
    enhanced_system_prompt = SYSTEM_PROMPT
    answer_check_info = state.get("_answer_check_result")
    if answer_check_info:
        if answer_check_info["is_correct"]:
            enhanced_system_prompt += f"\n\nIMPORTANT: The student just provided an answer '{answer_check_info['student_answer']}' for '{answer_check_info['expression']}'. This answer is CORRECT. You should congratulate them and encourage them. Do not use the math_check tool again - it has already been verified."
        else:
            attempts_count = state.get("attempts", 0)
            if attempts_count >= 2:
                enhanced_system_prompt += f"\n\nIMPORTANT: The student just provided an answer '{answer_check_info['student_answer']}' for '{answer_check_info['expression']}'. This answer is INCORRECT (correct answer: {answer_check_info['correct_answer']}). This is attempt #{attempts_count}. According to Rule 7, you must provide a worked example with explanation. The correct answer is {answer_check_info['correct_answer']}."
            else:
                enhanced_system_prompt += f"\n\nIMPORTANT: The student just provided an answer '{answer_check_info['student_answer']}' for '{answer_check_info['expression']}'. This answer is INCORRECT (correct answer: {answer_check_info['correct_answer']}). According to Rule 6, identify the mistake gently and give a hint, not the full solution. Do not reveal the answer yet."
    
    # Create prompt with conversation history
    prompt = ChatPromptTemplate.from_messages([
        ("system", enhanced_system_prompt),
        MessagesPlaceholder(variable_name="messages")
    ])
    
    # Fallback mode: If we have a simple math expression and LLM fails, handle it directly
    use_fallback = False
    fallback_response = None
    
    # Check if API key is valid before trying LLM
    # Priority: Groq > Gemini > OpenAI
    if use_groq:
        api_key_valid = groq_api_key and groq_api_key != "your-groq-api-key-here" and "your-groq" not in groq_api_key.lower()
    elif use_gemini and GEMINI_AVAILABLE:
        # For Gemini, we can try without explicit key (Cursor might provide it)
        # Or check if a valid Google API key is provided
        api_key_valid = True  # Try to use Gemini (might work with Cursor's default)
        if google_api_key:
            api_key_valid = google_api_key != "your-google-api-key" and not "your-google" in google_api_key.lower()
    else:
        api_key_valid = openai_api_key and openai_api_key != "sk-your-actual-key" and not "your-actual-key" in openai_api_key.lower()
    
    # Check if the last message looks like a student answer (a number)
    # Rule 5: Always check student answers using math_check tool
    is_student_answer = False
    potential_answer = None
    expression_to_check = None
    if last_message and hasattr(last_message, 'content') and isinstance(last_message, HumanMessage):
        content = str(last_message.content).strip()
        # Check if it's just a number (potential answer) or a number with text
        if re.match(r'^-?\d+\.?\d*$', content) or (re.search(r'^-?\d+\.?\d*$', content) and len(content) < 20):
            is_student_answer = True
            potential_answer = re.search(r'-?\d+\.?\d*', content).group(0) if re.search(r'-?\d+\.?\d*', content) else content
            # Look back in conversation to find the math question
            # First check previous user messages for the original question
            for prev_msg in reversed(messages[:-1]):  # Skip the last message (the answer)
                if isinstance(prev_msg, HumanMessage) and hasattr(prev_msg, 'content'):
                    prev_content = str(prev_msg.content).lower()
                    # Look for "what is X+Y" or "what is X plus Y" pattern
                    question_match = re.search(r'what\s+is\s+([\d+\-*/().\s]+)', prev_content)
                    if question_match:
                        math_expression = re.sub(r'\s+', '', question_match.group(1).strip())
                        # Normalize word operators
                        math_expression = re.sub(r'plus', '+', math_expression, flags=re.IGNORECASE)
                        math_expression = re.sub(r'minus', '-', math_expression, flags=re.IGNORECASE)
                        math_expression = re.sub(r'times', '*', math_expression, flags=re.IGNORECASE)
                        expression_to_check = math_expression
                        break
                # Also check AI messages for math expressions
                elif isinstance(prev_msg, AIMessage) and hasattr(prev_msg, 'content'):
                    msg_content = str(prev_msg.content)
                    # Look for math expressions in AI messages (e.g., "work on 3+4" or "solve 5*6")
                    expr_patterns = [
                        r'work on\s+([\d+\-*/().]+)',
                        r'solve\s+([\d+\-*/().]+)',
                        r'([\d+\-*/().]{3,})',  # Any math expression with 3+ chars
                    ]
                    for pattern in expr_patterns:
                        expr_match = re.search(pattern, msg_content, re.IGNORECASE)
                        if expr_match:
                            expr = expr_match.group(1).strip()
                            # Validate it's actually a math expression
                            if re.match(r'^[\d+\-*/().]+$', expr.replace(' ', '')):
                                expression_to_check = expr.replace(' ', '')
                                break
                    if expression_to_check:
                        break
    
    # Rule 5: Always check student answers using math_check tool
    # If student provided a numeric answer, automatically check it before LLM processing
    if is_student_answer and expression_to_check and potential_answer:
        print(f"📚 Rule 5: Student provided answer '{potential_answer}', automatically checking against '{expression_to_check}'")
        try:
            # Check the answer using math_check tool
            check_result = math_check.invoke({"expression": expression_to_check})
            correct_answer = check_result.get("result", "").strip()
            steps = check_result.get("steps", [])
            
            # Normalize answers for comparison
            def normalize_ans(ans):
                ans = str(ans).strip().lower()
                # Remove trailing zeros from decimals
                if '.' in ans:
                    ans = ans.rstrip('0').rstrip('.')
                return ans
            
            student_ans_normalized = normalize_ans(potential_answer)
            correct_ans_normalized = normalize_ans(correct_answer)
            
            is_correct = (student_ans_normalized == correct_ans_normalized or 
                         _normalize_answer(student_ans_normalized) == _normalize_answer(correct_ans_normalized))
            
            # Update state based on correctness
            if is_correct:
                state["attempts"] = 0
                state["last_student_answer"] = None
                state["mistake_type"] = None
                state["help_level"] = "hint"
                print(f"✅ Student answer '{potential_answer}' is CORRECT (expected: {correct_answer})")
            else:
                state["attempts"] = state.get("attempts", 0) + 1
                state["mistake_type"] = "calculation_error"
                state["last_student_answer"] = potential_answer
                
                if state["attempts"] >= 2:
                    state["help_level"] = "worked_example"
                print(f"❌ Student answer '{potential_answer}' is INCORRECT (expected: {correct_answer}, attempts: {state['attempts']})")
            
            # Store the check result in state for LLM to use
            state["_answer_check_result"] = {
                "is_correct": is_correct,
                "student_answer": potential_answer,
                "correct_answer": correct_answer,
                "expression": expression_to_check,
                "steps": steps
            }
        except Exception as check_error:
            print(f"⚠️  Error checking student answer: {check_error}")
            # Continue with normal LLM processing
    
    try:
        # Get response from LLM (only if we have a valid API key)
        print(f"📚 Tutor: Invoking LLM with {len(messages)} messages")
        response = None
        
        # If no valid API key, handle both questions and answers in fallback mode
        if not api_key_valid:
            # Handle student answers in fallback mode
            if is_student_answer and math_expression:
                print(f"📚 No valid API key, using fallback mode to check answer: {potential_answer} for {math_expression}")
                try:
                    result = math_check.invoke({"expression": math_expression})
                    correct_answer = result.get("result", "")
                    steps = result.get("steps", [])
                    
                    # Check if student answer is correct
                    student_ans = str(potential_answer).strip()
                    correct_ans = str(correct_answer).strip()
                    
                    # Normalize for comparison
                    def normalize_ans(ans):
                        ans = ans.strip().lower()
                        # Remove trailing zeros from decimals
                        if '.' in ans:
                            ans = ans.rstrip('0').rstrip('.')
                        return ans
                    
                    is_correct = (student_ans == correct_ans or 
                                 normalize_ans(student_ans) == normalize_ans(correct_ans))
                    
                    if is_correct:
                        fallback_response = f"Excellent! {potential_answer} is correct! Great job working through {math_expression}.\n\nWould you like to try another problem?"
                    else:
                        fallback_response = f"Not quite. Let me help you think through this.\n\nFor {math_expression}, let's break it down step by step. Can you try again? Think about what operation you need to do."
                    
                    messages.append(AIMessage(content=fallback_response))
                    state["messages"] = messages
                    if is_correct:
                        state["attempts"] = 0
                    else:
                        state["attempts"] = state.get("attempts", 0) + 1
                    return state
                except Exception as fallback_error:
                    print(f"❌ Fallback mode failed for answer check: {fallback_error}")
            
            # If no valid API key and we have a simple math question, skip LLM and use fallback directly
            if math_expression and not is_student_answer:
                print(f"📚 No valid API key, using fallback mode for expression: {math_expression}")
                try:
                    result = math_check.invoke({"expression": math_expression})
                    answer = result.get("result", "")
                    steps = result.get("steps", [])
                    
                    # Create a helpful response following the teaching rules
                    # Rule 1: Never give the final answer immediately
                    # Rule 2: Ask at least one guiding question before explaining
                    if '+' in math_expression:
                        # Extract numbers for a more helpful question
                        parts = math_expression.split('+')
                        if len(parts) == 2:
                            try:
                                num1, num2 = parts[0].strip(), parts[1].strip()
                                fallback_response = f"Great question! Let's work on {math_expression} together.\n\nCan you tell me what you get when you add {num1} and {num2}? Try working it out step by step."
                            except:
                                fallback_response = f"Great question! Let's work on {math_expression} together.\n\nCan you tell me what you get when you add these numbers? Try working it out step by step."
                        else:
                            fallback_response = f"Great question! Let's work on {math_expression} together.\n\nCan you tell me what you get when you add these numbers? Try working it out step by step."
                    elif '-' in math_expression:
                        fallback_response = f"Great question! Let's work on {math_expression} together.\n\nCan you tell me what you get when you subtract these numbers? Try working it out step by step."
                    elif '*' in math_expression:
                        fallback_response = f"Great question! Let's work on {math_expression} together.\n\nCan you tell me what you get when you multiply these numbers? Try working it out step by step."
                    elif '/' in math_expression:
                        fallback_response = f"Great question! Let's work on {math_expression} together.\n\nCan you tell me what you get when you divide these numbers? Try working it out step by step."
                    else:
                        fallback_response = f"Great question! Let's work on {math_expression} together.\n\nCan you try solving this step by step? What do you think the answer might be?"
                    
                    use_fallback = True
                    print(f"✅ Fallback mode successful: asking guiding question")
                    # Use fallback - return early
                    messages.append(AIMessage(content=fallback_response))
                    state["messages"] = messages
                    return state
                except Exception as fallback_error:
                    print(f"❌ Fallback mode failed: {fallback_error}")
                    # Continue to show API key error
        
        try:
            chain = prompt | llm_with_tools
            response = chain.invoke({"messages": messages})
        except Exception as llm_error:
            error_str = str(llm_error)
            print(f"❌ LLM invocation error: {error_str}")
            
            # If we have a simple math question, try fallback mode
            if math_expression:
                print(f"📚 Attempting fallback mode for expression: {math_expression}")
                try:
                    result = math_check.invoke({"expression": math_expression})
                    answer = result.get("result", "")
                    steps = result.get("steps", [])
                    
                    # Create a helpful response following the teaching rules
                    # Rule 1: Never give the final answer immediately
                    # Rule 2: Ask at least one guiding question before explaining
                    if '+' in math_expression:
                        # Extract numbers for a more helpful question
                        parts = math_expression.split('+')
                        if len(parts) == 2:
                            try:
                                num1, num2 = parts[0].strip(), parts[1].strip()
                                fallback_response = f"Great question! Let's work on {math_expression} together.\n\nCan you tell me what you get when you add {num1} and {num2}? Try working it out step by step."
                            except:
                                fallback_response = f"Great question! Let's work on {math_expression} together.\n\nCan you tell me what you get when you add these numbers? Try working it out step by step."
                        else:
                            fallback_response = f"Great question! Let's work on {math_expression} together.\n\nCan you tell me what you get when you add these numbers? Try working it out step by step."
                    elif '-' in math_expression:
                        fallback_response = f"Great question! Let's work on {math_expression} together.\n\nCan you tell me what you get when you subtract these numbers? Try working it out step by step."
                    elif '*' in math_expression:
                        fallback_response = f"Great question! Let's work on {math_expression} together.\n\nCan you tell me what you get when you multiply these numbers? Try working it out step by step."
                    elif '/' in math_expression:
                        fallback_response = f"Great question! Let's work on {math_expression} together.\n\nCan you tell me what you get when you divide these numbers? Try working it out step by step."
                    else:
                        fallback_response = f"Great question! Let's work on {math_expression} together.\n\nCan you try solving this step by step? What do you think the answer might be?"
                    
                    use_fallback = True
                    print(f"✅ Fallback mode successful: asking guiding question")
                    # Use fallback - return early
                    messages.append(AIMessage(content=fallback_response))
                    state["messages"] = messages
                    return state
                except Exception as fallback_error:
                    print(f"❌ Fallback mode also failed: {fallback_error}")
                    # Fallback failed, raise the original error
                    provider_name = "Groq" if use_groq else ("Gemini" if (use_gemini and GEMINI_AVAILABLE) else "OpenAI")
                    if "api key" in error_str.lower() or "401" in error_str or "authentication" in error_str.lower():
                        raise ValueError(f"{provider_name} API key is invalid or not set. Please check your .env file.")
                    elif "429" in error_str or "quota" in error_str.lower() or "insufficient_quota" in error_str.lower():
                        raise ValueError(f"{provider_name} API quota exceeded. Please check your billing and usage.")
                    raise
            else:
                # Check if it's a simple greeting - provide fallback response
                if is_simple_greeting:
                    greeting_response = "Hi! I'm MathTutorHS, your math tutor for high school! I can help you with Algebra, Geometry, Trigonometry, Pre-Calculus, and Calculus. You can ask me questions like 'help me with derivatives' or 'explain quadratic equations'. What would you like to work on today?"
                    messages.append(AIMessage(content=greeting_response))
                    state["messages"] = messages
                    print(f"✅ Using greeting fallback response")
                    return state
                
                # No fallback possible, raise the error
                provider_name = "Groq" if use_groq else ("Gemini" if (use_gemini and GEMINI_AVAILABLE) else "OpenAI")
                if "api key" in error_str.lower() or "401" in error_str or "authentication" in error_str.lower():
                    raise ValueError(f"{provider_name} API key is invalid or not set. Please check your .env file.")
                elif "429" in error_str or "quota" in error_str.lower() or "insufficient_quota" in error_str.lower():
                    raise ValueError(f"{provider_name} API quota exceeded. Please check your billing and usage.")
                raise
        
        # If we got here, LLM worked (no exception)
        # Ensure response is valid
        if not response:
            raise ValueError("LLM returned empty response")
        
        print(f"📚 Tutor: Got response, type: {type(response)}")
        if hasattr(response, 'tool_calls'):
            print(f"📚 Tutor: Response has {len(response.tool_calls) if response.tool_calls else 0} tool calls")
        if hasattr(response, 'content'):
            print(f"📚 Tutor: Response content length: {len(str(response.content)) if response.content else 0}")
        
        # Check if tool calls are needed
        tool_calls = []
        if hasattr(response, 'tool_calls') and response.tool_calls:
            tool_calls = response.tool_calls
            print(f"📚 Tutor: Found {len(tool_calls)} tool calls")
        
        # Process tool calls
        if tool_calls and len(tool_calls) > 0:
            for tool_call in tool_calls:
                try:
                    # Handle different tool_call formats
                    if isinstance(tool_call, dict):
                        tool_name = tool_call.get("name", "")
                        tool_args = tool_call.get("args", {})
                        tool_call_id = tool_call.get("id", "")
                    else:
                        # Handle ToolCall object
                        tool_name = getattr(tool_call, "name", "")
                        tool_args = getattr(tool_call, "args", {})
                        tool_call_id = getattr(tool_call, "id", "")
                    
                    if tool_name == "math_check":
                        expression = tool_args.get("expression", "")
                        if not expression:
                            # Try to extract from last student message
                            for msg in reversed(messages):
                                if isinstance(msg, HumanMessage) and hasattr(msg, 'content'):
                                    student_msg = str(msg.content)
                                    # Try to extract math expression from question
                                    # Look for patterns like "what is 1+2" or "1+2"
                                    import re
                                    # Extract math expressions from the message
                                    math_patterns = re.findall(r'[\d+\-*/().]+', student_msg)
                                    if math_patterns:
                                        # Use the first/longest math expression found
                                        expression = max(math_patterns, key=len)
                                    else:
                                        expression = student_msg
                                    break
                        
                        if not expression:
                            expression = "0"  # Fallback
                        
                        print(f"🔢 Math check: evaluating expression '{expression}'")
                        result = math_check.invoke({"expression": expression})
                        print(f"🔢 Math check result: {result.get('result')}")
                        # Add tool result as ToolMessage
                        tool_message = ToolMessage(
                            content=json.dumps(result),
                            tool_call_id=tool_call_id or f"call_{len(messages)}"
                        )
                        messages.append(tool_message)
                        
                        # Check if student answer matches (if provided)
                        student_answer = last_student_answer
                        if student_answer:
                            # Normalize answers for comparison
                            student_ans = str(student_answer).strip().lower()
                            correct_ans = str(result.get("result", "")).strip().lower()
                            
                            # Simple comparison
                            if student_ans == correct_ans or _normalize_answer(student_ans) == _normalize_answer(correct_ans):
                                # Correct answer
                                state["attempts"] = 0
                                state["last_student_answer"] = None
                                state["mistake_type"] = None
                            else:
                                # Incorrect answer
                                state["attempts"] = attempts + 1
                                state["mistake_type"] = "calculation_error"
                                
                                if state["attempts"] >= 2:
                                    state["help_level"] = "worked_example"
                    
                    elif tool_name == "generate_practice_problem":
                        result = generate_practice_problem.invoke(tool_args)
                        tool_message = ToolMessage(
                            content=json.dumps(result),
                            tool_call_id=tool_call_id or f"call_{len(messages)}"
                        )
                        messages.append(tool_message)
                except Exception as tool_error:
                    print(f"Error processing tool call: {tool_error}")
                    # Continue with other tool calls
                    continue
            
            # Add the tool-calling response to messages
            messages.append(response)
            
            # Get final response after tool execution
            try:
                final_chain = prompt | llm
                final_response = final_chain.invoke({"messages": messages})
                final_content = final_response.content if hasattr(final_response, 'content') else str(final_response)
                if final_content:
                    messages.append(AIMessage(content=final_content))
                else:
                    messages.append(AIMessage(content="Let me help you with that math problem. Can you tell me what you're working on?"))
            except Exception as final_error:
                print(f"❌ Error getting final response: {final_error}")
                import traceback
                traceback.print_exc()
                # Add a fallback message
                messages.append(AIMessage(content="Let me help you with that math problem. Can you tell me what you're working on?"))
        else:
            # No tool calls - response should have content
            response_content = None
            if hasattr(response, 'content'):
                response_content = response.content
            elif hasattr(response, 'text'):
                response_content = response.text
            
            if response_content and str(response_content).strip():
                # Response has content, add it
                messages.append(response)
            else:
                # Response doesn't have content, get a new one without tools
                print("⚠️  Response has no content, getting response without tools")
                try:
                    simple_chain = prompt | llm
                    simple_response = simple_chain.invoke({"messages": messages})
                    simple_content = simple_response.content if hasattr(simple_response, 'content') else str(simple_response)
                    if simple_content and str(simple_content).strip():
                        messages.append(AIMessage(content=simple_content))
                    else:
                        messages.append(AIMessage(content="I'm here to help you with math! What would you like to work on?"))
                except Exception as simple_error:
                    print(f"❌ Error getting simple response: {simple_error}")
                    import traceback
                    traceback.print_exc()
                    messages.append(AIMessage(content="I'm here to help you with math! What would you like to work on?"))
        
        state["messages"] = messages
        
        # Clean up temporary answer check result after processing
        if "_answer_check_result" in state:
            del state["_answer_check_result"]
        
        return state
        
    except Exception as e:
        import traceback
        error_msg = str(e)
        error_traceback = traceback.format_exc()
        print(f"❌ Tutoring node error: {error_msg}")
        print(f"Full traceback:\n{error_traceback}")
        
        # Determine which provider is being used for better error messages
        provider_name = "API"
        provider_key_name = "API key"
        if use_groq:
            provider_name = "Groq"
            provider_key_name = "GROQ_API_KEY"
        elif use_gemini and GEMINI_AVAILABLE:
            provider_name = "Gemini"
            provider_key_name = "GOOGLE_API_KEY"
        else:
            provider_name = "OpenAI"
            provider_key_name = "OPENAI_API_KEY"
        
        # Check for specific error types
        if "api key" in error_msg.lower() or "authentication" in error_msg.lower() or "401" in error_msg:
            error_content = f"I need a valid {provider_name} API key to help you. Please check your configuration."
        elif "quota" in error_msg.lower() or "429" in error_msg or "insufficient_quota" in error_msg.lower():
            if provider_name == "Groq":
                error_content = f"I've run out of {provider_name} API credits. Please check your usage at https://console.groq.com/usage"
            else:
                error_content = f"I've run out of {provider_name} API credits. Please check your billing and usage."
        elif "openai" in error_msg.lower() or "groq" in error_msg.lower() or "gemini" in error_msg.lower():
            error_content = f"I'm having trouble connecting to {provider_name}. Please check your API key and try again."
        else:
            error_content = f"I encountered an error: {error_msg[:100]}. Please try again or ask a different question."
        
        # Set error in state with full details
        state["error"] = error_msg
        
        # Always add a clear error message to the conversation
        error_content_to_add = error_content
        if "quota" in error_msg.lower() or "429" in error_msg:
            if provider_name == "Groq":
                error_content_to_add = f"I've run out of {provider_name} API credits. Please check your usage at https://console.groq.com/usage"
            else:
                error_content_to_add = f"I've run out of {provider_name} API credits. Please check your billing and add credits."
        elif "api key" in error_msg.lower() or "401" in error_msg or "authentication" in error_msg.lower() or "didn't provide" in error_msg.lower():
            if provider_name == "Groq":
                error_content_to_add = f"I need a valid {provider_name} API key to help you. Please check your .env file and make sure {provider_key_name} is set correctly, then restart the server. Get your key from https://console.groq.com/keys"
            else:
                error_content_to_add = f"I need a valid {provider_name} API key to help you. Please check your .env file and make sure {provider_key_name} is set correctly, then restart the server."
        
        # Ensure we have at least one message
        if not messages or not any(isinstance(m, AIMessage) for m in messages):
            messages.append(AIMessage(content=error_content_to_add))
        else:
            # Add error message (don't replace, so user can see the conversation)
            messages.append(AIMessage(content=error_content_to_add))
        
        state["messages"] = messages
        print(f"📚 Added error message to state: {error_content_to_add[:100]}...")
        return state


def _normalize_answer(ans: str) -> str:
    """Normalize answer for comparison (handles fractions, decimals, etc.)"""
    ans = ans.strip().lower()
    # Remove spaces
    ans = ans.replace(" ", "")
    # Handle mixed numbers (e.g., "1 1/4" -> "5/4")
    if " " in ans and "/" in ans:
        parts = ans.split()
        if len(parts) == 2:
            try:
                whole = int(parts[0])
                frac = parts[1]
                if "/" in frac:
                    num, den = map(int, frac.split("/"))
                    total_num = whole * den + num
                    ans = f"{total_num}/{den}"
            except:
                pass
    return ans

