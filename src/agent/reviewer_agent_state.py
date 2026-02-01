"""State schema for the Reviewer Agent"""

from typing import TypedDict, List, Optional, Dict, Any
from langchain_core.messages import BaseMessage


class ReviewerAgentState(TypedDict):
    """State schema for the Reviewer Agent"""
    
    # Input - can accept text directly or from URL/PDF
    article_text: Optional[str]  # Direct text input
    article_url: Optional[str]  # URL to the article
    article_pdf: Optional[str]  # Path to uploaded PDF file
    
    # Extracted content
    content: Optional[str]  # Final content to review
    
    # Review results
    review_summary: Optional[str]  # Overall review summary
    strengths: Optional[List[str]]  # List of strengths identified
    weaknesses: Optional[List[str]]  # List of weaknesses identified
    improvements: Optional[List[str]]  # List of specific improvement suggestions
    scores: Optional[Dict[str, float]]  # Scores for different aspects
    
    # Detailed feedback
    grammar_issues: Optional[List[str]]  # Grammar and spelling issues
    style_suggestions: Optional[List[str]]  # Writing style suggestions
    structure_feedback: Optional[str]  # Structure and organization feedback
    content_suggestions: Optional[List[str]]  # Content enhancement suggestions
    
    # Conversation
    messages: List[BaseMessage]  # Conversation history
    
    # Error handling
    error: Optional[str]  # Error messages



