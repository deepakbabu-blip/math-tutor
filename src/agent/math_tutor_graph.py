"""LangGraph definition for the Math Tutor agent"""

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from .math_tutor_state import MathTutorState
from .math_tutor_nodes import tutor_node


def create_math_tutor_graph():
    """Create and return the Math Tutor LangGraph agent"""
    
    # Create the graph
    workflow = StateGraph(MathTutorState)
    
    # Add the main tutor node
    workflow.add_node("tutor", tutor_node)
    
    # Define the flow - tutor responds and ends (conversation handled via state/memory)
    workflow.set_entry_point("tutor")
    workflow.add_edge("tutor", END)
    
    # Add memory for conversation history
    memory = MemorySaver()
    
    # Compile the graph
    app = workflow.compile(checkpointer=memory)
    
    return app


# Create the agent instance
math_tutor_agent = create_math_tutor_graph()

