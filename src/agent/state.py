"""State schema for the LangGraph agent"""

from typing import TypedDict, List, Optional, Dict, Any
from langchain_core.messages import BaseMessage


class AgentState(TypedDict):
    """State schema for the blog generation agent"""
    
    # Topic information
    topic: Optional[str]  # Selected trending topic
    topic_info: Optional[Dict[str, Any]]  # Web search results about topic
    trending_topics: Optional[List[Dict[str, Any]]]  # List of discovered topics
    
    # Generated content
    blog_content: Optional[str]  # Generated blog post
    summary_post: Optional[str]  # Generated summary with hashtags
    hashtags: Optional[List[str]]  # Extracted hashtags
    
    # Metadata
    messages: List[BaseMessage]  # Conversation history
    error: Optional[str]  # Error messages
    word_counts: Optional[Dict[str, int]]  # Word counts for validation


