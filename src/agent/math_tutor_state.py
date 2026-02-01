"""State schema for the Math Tutor agent"""

from typing import TypedDict, List, Optional, Dict, Any
from langchain_core.messages import BaseMessage


class MathTutorState(TypedDict):
    """State schema for the Math Tutor agent"""
    
    # Session tracking
    topic: Optional[str]  # Current math topic (fractions, ratios, integers)
    attempts: int  # Number of incorrect attempts
    last_student_answer: Optional[str]  # Last answer from student
    mistake_type: Optional[str]  # Type of mistake identified
    help_level: str  # "hint" or "worked_example"
    
    # Conversation
    messages: List[BaseMessage]  # Conversation history
    
    # Error handling
    error: Optional[str]  # Error messages

