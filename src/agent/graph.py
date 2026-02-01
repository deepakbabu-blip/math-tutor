"""LangGraph definition for the blog generation agent"""

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from .state import AgentState
from .nodes import (
    topic_discovery_node,
    topic_selection_node,
    research_node,
    blog_generation_node,
    summary_generation_node,
    validation_node
)


def should_discover_topics(state: AgentState) -> str:
    """Conditional edge: discover topics if none provided"""
    if state.get("topic"):
        return "skip_to_research"
    return "discover"


def create_agent_graph():
    """Create and return the LangGraph agent"""
    
    # Create the graph
    workflow = StateGraph(AgentState)
    
    # Add nodes
    workflow.add_node("discover_topics", topic_discovery_node)
    workflow.add_node("select_topic", topic_selection_node)
    workflow.add_node("research", research_node)
    workflow.add_node("generate_blog", blog_generation_node)
    workflow.add_node("generate_summary", summary_generation_node)
    workflow.add_node("validate", validation_node)
    
    # Define the flow with conditional routing
    workflow.set_entry_point("discover_topics")
    workflow.add_conditional_edges(
        "discover_topics",
        should_discover_topics,
        {
            "discover": "select_topic",
            "skip_to_research": "research"  # Skip selection if topic already provided
        }
    )
    workflow.add_edge("select_topic", "research")
    workflow.add_edge("research", "generate_blog")
    workflow.add_edge("generate_blog", "generate_summary")
    workflow.add_edge("generate_summary", "validate")
    workflow.add_edge("validate", END)
    
    # Add memory for conversation history
    memory = MemorySaver()
    
    # Compile the graph
    app = workflow.compile(checkpointer=memory)
    
    return app


# Create the agent instance
agent = create_agent_graph()

