"""API endpoints for Math Tutor agent"""

from typing import Optional, List
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
import time

try:
    from ..agent.math_tutor_graph import math_tutor_agent
    from ..agent.math_tutor_state import MathTutorState
    from langchain_core.messages import HumanMessage
    from ..agent.math_tutor_observability import (
        track_math_tutor_interaction,
        detect_topic
    )
except Exception as e:
    print(f"❌ Error importing math tutor agent: {e}")
    import traceback
    traceback.print_exc()
    raise


router = APIRouter(prefix="/math-tutor", tags=["math-tutor"])


class MathTutorMessage(BaseModel):
    """Message from student"""
    message: str = Field(..., description="Student's question or answer")
    thread_id: Optional[str] = Field(None, description="Thread ID for conversation continuity")


class MathTutorResponse(BaseModel):
    """Response from math tutor"""
    response: str = Field(..., description="Tutor's response")
    thread_id: str = Field(..., description="Thread ID for this conversation")
    attempts: int = Field(0, description="Number of incorrect attempts")
    help_level: str = Field("hint", description="Current help level")


@router.post("/chat", response_model=MathTutorResponse)
async def chat_with_tutor(request: MathTutorMessage):
    """Chat with the math tutor"""
    
    import re
    import uuid
    
    start_time = time.time()
    
    # Use a unique thread_id for each user session if not provided
    thread_id = request.thread_id
    is_new_session = False
    if not thread_id:
        thread_id = f"math_tutor_{uuid.uuid4().hex[:8]}"
        is_new_session = True
    config = {"configurable": {"thread_id": thread_id}}
    
    print(f"📚 Math Tutor: Received message '{request.message[:50]}...' for thread {thread_id}")
    
    try:
        # Add student message first
        student_message = request.message.strip()
        if not student_message:
            return MathTutorResponse(
                response="Please ask me a math question!",
                thread_id=thread_id,
                attempts=0,
                help_level="hint"
            )
        
        # Get current state from checkpointer or initialize
        
        # Try to get existing state
        state_dict = None
        try:
            current_state = await math_tutor_agent.aget_state(config)
            if current_state and hasattr(current_state, 'values') and current_state.values:
                state_dict = dict(current_state.values)
                print(f"📚 Math Tutor: Found existing state with {len(state_dict.get('messages', []))} messages")
        except Exception as e:
            print(f"📚 Math Tutor: No existing state found (this is normal for first message): {e}")
            state_dict = None
        
        # Initialize or update state
        if state_dict is None:
            # New conversation
            state_dict = {
                "topic": None,
                "attempts": 0,
                "last_student_answer": None,
                "mistake_type": None,
                "help_level": "hint",
                "messages": [],
                "error": None
            }
        
        # Add student message
        if "messages" not in state_dict:
            state_dict["messages"] = []
        state_dict["messages"].append(HumanMessage(content=student_message))
        
        # Check if message looks like an answer (contains numbers/math)
        if re.search(r'\d+', student_message):
            state_dict["last_student_answer"] = student_message
        
        # Ensure all required fields are present
        initial_state: MathTutorState = {
            "topic": state_dict.get("topic"),
            "attempts": state_dict.get("attempts", 0),
            "last_student_answer": state_dict.get("last_student_answer"),
            "mistake_type": state_dict.get("mistake_type"),
            "help_level": state_dict.get("help_level", "hint"),
            "messages": state_dict.get("messages", []),
            "error": state_dict.get("error")
        }
        
        # Run the agent
        print(f"📚 Math Tutor: Invoking agent with {len(initial_state.get('messages', []))} messages")
        final_state = await math_tutor_agent.ainvoke(initial_state, config)
        print(f"📚 Math Tutor: Agent completed, final state has {len(final_state.get('messages', []))} messages")
        
        # Extract messages first
        messages = final_state.get("messages", [])
        last_response = ""
        
        # Look for the most recent AIMessage with content
        for msg in reversed(messages):
            if hasattr(msg, 'content'):
                content = msg.content
                if isinstance(content, str) and content.strip():
                    # Check if it's an AIMessage
                    if msg.__class__.__name__ == 'AIMessage':
                        last_response = content.strip()
                        print(f"📚 Found AIMessage: {last_response[:100]}...")
                        break
        
        # Check for errors in state (this takes priority)
        error_msg = final_state.get("error")
        if error_msg:
            print(f"⚠️  Agent returned error in state: {error_msg}")
            # Check if error message contains specific error types
            if "quota" in error_msg.lower() or "429" in error_msg or "insufficient_quota" in error_msg.lower():
                last_response = "I've run out of OpenAI API credits. Please check your billing and add credits at https://platform.openai.com/usage"
            elif "api key" in error_msg.lower() or "401" in error_msg or "authentication" in error_msg.lower() or "invalid" in error_msg.lower() or "didn't provide" in error_msg.lower():
                last_response = "I need a valid OpenAI API key to help you. Please:\n1. Get your API key from https://platform.openai.com/api-keys\n2. Open the .env file in the project directory\n3. Set OPENAI_API_KEY=sk-your-actual-key\n4. Save the file and restart the server"
            else:
                # Use the error message from state, or the AIMessage if it's more informative
                if not last_response or "error" in last_response.lower() or "sorry" in last_response.lower():
                    last_response = f"I encountered an error: {error_msg[:200]}. Please check your OpenAI API key and billing status."
        
        # If no response found, use fallback
        if not last_response:
            last_response = "I'm here to help you with math! What would you like to work on?"
        
        # Enhance error messages if they're generic
        if last_response and ("sorry" in last_response.lower() and "error" in last_response.lower() and "try again" in last_response.lower()):
            # Generic error - check if we have more info
            if error_msg:
                if "quota" in error_msg.lower() or "429" in error_msg:
                    last_response = "I've run out of OpenAI API credits. Please check your billing at https://platform.openai.com/usage"
                elif "api key" in error_msg.lower() or "401" in error_msg:
                    last_response = "I need a valid OpenAI API key. Please check your .env file and restart the server."
                else:
                    last_response = f"Error: {error_msg[:150]}"
        
        end_time = time.time()
        attempts = final_state.get("attempts", 0)
        help_level = final_state.get("help_level", "hint")
        
        # Detect if answer was correct
        is_correct = None
        response_lower = last_response.lower()
        if any(word in response_lower for word in ["correct", "right", "excellent", "great job", "awesome", "perfect"]):
            is_correct = True
        elif any(word in response_lower for word in ["not quite", "incorrect", "wrong", "try again"]):
            is_correct = False
        
        # Track interaction for observability
        try:
            track_math_tutor_interaction(
                thread_id=thread_id,
                student_message=request.message,
                tutor_response=last_response,
                start_time=start_time,
                end_time=end_time,
                attempts=attempts,
                help_level=help_level,
                topic=None,  # Will be auto-detected
                is_correct=is_correct,
                is_new_session=is_new_session
            )
        except Exception as track_error:
            print(f"⚠️  Error tracking interaction: {track_error}")
            # Don't fail the request if tracking fails
        
        return MathTutorResponse(
            response=last_response,
            thread_id=thread_id,
            attempts=attempts,
            help_level=help_level
        )
        
    except Exception as e:
        import traceback
        error_detail = str(e)
        error_traceback = traceback.format_exc()
        print(f"❌ Math Tutor API Error: {error_detail}")
        print(f"Full traceback:\n{error_traceback}")
        
        # Provide more specific error messages
        error_message = "I'm sorry, I encountered an error. "
        if "quota" in error_detail.lower() or "429" in error_detail or "insufficient_quota" in error_detail.lower():
            error_message += "I've run out of OpenAI API credits. Please check your billing and add credits at https://platform.openai.com/usage"
        elif "api key" in error_detail.lower() or "authentication" in error_detail.lower():
            error_message += "Please check that your OpenAI API key is set correctly in the .env file."
        elif "openai" in error_detail.lower():
            error_message += "There was an issue connecting to OpenAI. Please check your API key and internet connection."
        else:
            error_message += f"Error: {error_detail[:100]}"
        
        # Return a user-friendly error instead of raising HTTPException
        return MathTutorResponse(
            response=error_message,
            thread_id=thread_id or "error",
            attempts=0,
            help_level="hint"
        )


@router.get("/health")
async def health():
    """Health check for math tutor"""
    return {"status": "healthy", "service": "math-tutor"}


@router.get("/metrics/usage")
async def get_usage_metrics(days: int = 7):
    """Get usage metrics for the math tutor"""
    from ..agent.math_tutor_observability import get_math_tutor_usage_metrics
    return get_math_tutor_usage_metrics(days=days)


@router.get("/metrics/quality")
async def get_quality_metrics(days: int = 7):
    """Get quality metrics for the math tutor"""
    from ..agent.math_tutor_observability import get_math_tutor_quality_metrics
    return get_math_tutor_quality_metrics(days=days)


@router.get("/metrics/satisfaction")
async def get_satisfaction_metrics(days: int = 7):
    """Get student satisfaction metrics"""
    from ..agent.math_tutor_observability import get_math_tutor_satisfaction_metrics
    return get_math_tutor_satisfaction_metrics(days=days)


@router.get("/metrics/summary")
async def get_metrics_summary(days: int = 7):
    """Get combined metrics summary"""
    from ..agent.math_tutor_observability import (
        get_math_tutor_usage_metrics,
        get_math_tutor_quality_metrics,
        get_math_tutor_satisfaction_metrics
    )
    usage = get_math_tutor_usage_metrics(days=days)
    quality = get_math_tutor_quality_metrics(days=days)
    satisfaction = get_math_tutor_satisfaction_metrics(days=days)
    return {
        "usage": usage,
        "quality": quality,
        "satisfaction": satisfaction,
        "period_days": days
    }


@router.get("/traces")
async def get_traces(limit: int = 50):
    """Get recent interaction traces"""
    from ..agent.math_tutor_observability import get_math_tutor_recent_traces
    return {"traces": get_math_tutor_recent_traces(limit=limit)}


@router.get("/traces/{interaction_id}")
async def get_trace_details(interaction_id: str):
    """Get detailed trace for a specific interaction"""
    from ..agent.math_tutor_observability import get_math_tutor_trace
    trace = get_math_tutor_trace(interaction_id)
    if not trace:
        raise HTTPException(status_code=404, detail="Trace not found")
    return trace

