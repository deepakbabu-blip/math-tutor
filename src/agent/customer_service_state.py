"""State schema for the customer service agent"""

from typing import TypedDict, List, Optional, Dict, Any
from langchain_core.messages import BaseMessage


class CustomerServiceState(TypedDict):
    """State schema for the customer service agent"""
    
    # Customer information
    customer_id: Optional[str]
    customer_name: Optional[str]
    customer_email: Optional[str]
    
    # Conversation
    messages: List[BaseMessage]  # Conversation history
    user_query: Optional[str]  # Current user query
    agent_response: Optional[str]  # Agent's response
    
    # Context
    intent: Optional[str]  # Detected intent (product_inquiry, order_status, return, etc.)
    products: Optional[List[Dict[str, Any]]]  # Relevant products found
    order_info: Optional[Dict[str, Any]]  # Order information if applicable
    
    # Metadata
    error: Optional[str]  # Error messages
    session_id: Optional[str]  # Session identifier

