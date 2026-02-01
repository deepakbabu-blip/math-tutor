"""LangGraph definition for the Blog Review agent"""

from langgraph.graph import StateGraph, END

from .blog_review_state import BlogReviewState
from .blog_review_nodes import extract_content_node, review_node


def create_blog_review_graph():
    """Create and return the Blog Review LangGraph agent"""
    
    # Create the graph
    workflow = StateGraph(BlogReviewState)
    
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
blog_review_agent = create_blog_review_graph()

