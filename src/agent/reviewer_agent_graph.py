"""LangGraph definition for the Reviewer Agent"""

from langgraph.graph import StateGraph, END

from .reviewer_agent_state import ReviewerAgentState
from .reviewer_agent_nodes import extract_content_node, review_node


def create_reviewer_agent_graph():
    """Create and return the Reviewer Agent LangGraph"""
    
    # Create the graph
    workflow = StateGraph(ReviewerAgentState)
    
    # Add nodes
    workflow.add_node("extract_content", extract_content_node)
    workflow.add_node("review", review_node)
    
    # Define the flow
    workflow.set_entry_point("extract_content")
    workflow.add_edge("extract_content", "review")
    workflow.add_edge("review", END)
    
    # Compile the graph
    app = workflow.compile()
    
    return app


# Create the agent instance
reviewer_agent = create_reviewer_agent_graph()


