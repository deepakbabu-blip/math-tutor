"""LangGraph definition for the customer service agent"""

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from .customer_service_state import CustomerServiceState
from .customer_service_nodes import (
    intent_classification_node,
    tool_use_node,
    response_generation_node
)


def create_customer_service_graph():
    """Create and return the LangGraph customer service agent"""
    
    # Create the graph
    workflow = StateGraph(CustomerServiceState)
    
    # Add nodes
    workflow.add_node("classify_intent", intent_classification_node)
    workflow.add_node("use_tools", tool_use_node)
    workflow.add_node("generate_response", response_generation_node)
    
    # Define the flow
    workflow.set_entry_point("classify_intent")
    workflow.add_edge("classify_intent", "use_tools")
    workflow.add_edge("use_tools", "generate_response")
    workflow.add_edge("generate_response", END)
    
    # Add memory for conversation history
    memory = MemorySaver()
    
    # Compile the graph
    app = workflow.compile(checkpointer=memory)
    
    return app


# Create the agent instance
customer_service_agent = create_customer_service_graph()

