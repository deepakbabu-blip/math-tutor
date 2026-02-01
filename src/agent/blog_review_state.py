"""State schema for the Blog Review agent"""

from typing import TypedDict, List, Optional, Dict, Any
from langchain_core.messages import BaseMessage


class BlogReviewState(TypedDict):
    """State schema for the Blog Review agent"""
    
    # Input
    blog_url: Optional[str]  # URL to the blog/article
    blog_pdf: Optional[str]  # Path to uploaded PDF file
    blog_content: Optional[str]  # Extracted blog content
    
    # Review results
    review_summary: Optional[str]  # Overall review summary
    strengths: Optional[List[str]]  # List of strengths
    weaknesses: Optional[List[str]]  # List of weaknesses
    recommendations: Optional[List[str]]  # List of improvement recommendations
    score: Optional[Dict[str, float]]  # Scores for different aspects (clarity, structure, engagement, etc.)
    
    # Conversation
    messages: List[BaseMessage]  # Conversation history
    
    # Error handling
    error: Optional[str]  # Error messages

