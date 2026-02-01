"""Node implementations for the customer service agent"""

from typing import Dict, Any
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from .customer_service_state import CustomerServiceState
from .customer_service_tools import (
    search_products,
    get_product_details,
    get_order_status,
    get_shipping_info,
    process_return_request,
    get_store_policies
)
from .config import setup_langsmith

# Ensure LangSmith is set up
setup_langsmith()

# Initialize LLM
llm = ChatOpenAI(
    model="gpt-4o",
    temperature=0.7,
    max_tokens=1000
)

# Bind tools to LLM
tools = [
    search_products,
    get_product_details,
    get_order_status,
    get_shipping_info,
    process_return_request,
    get_store_policies
]

llm_with_tools = llm.bind_tools(tools)


def intent_classification_node(state: CustomerServiceState) -> CustomerServiceState:
    """Classify the user's intent from their query"""
    print("🔍 Classifying user intent...")
    
    user_query = state.get("user_query") or ""
    if not user_query:
        state["intent"] = "general"
        return state
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are an intent classifier for a customer service agent.
        Classify the user's query into one of these categories:
        - product_inquiry: Questions about products, searching for products, product details
        - order_status: Checking order status, tracking orders
        - shipping: Questions about shipping, delivery times, tracking
        - return: Return requests, refunds, exchanges
        - policy: Questions about store policies, shipping policies, return policies
        - general: General questions, greetings, other inquiries
        
        Respond with ONLY the category name."""),
        ("human", f"User query: {user_query}")
    ])
    
    try:
        chain = prompt | llm
        response = chain.invoke({})
        intent = response.content.strip().lower() if hasattr(response, 'content') else "general"
        
        # Normalize intent
        if "product" in intent:
            intent = "product_inquiry"
        elif "order" in intent or "status" in intent:
            intent = "order_status"
        elif "shipping" in intent or "delivery" in intent or "tracking" in intent:
            intent = "shipping"
        elif "return" in intent or "refund" in intent:
            intent = "return"
        elif "policy" in intent or "polic" in intent:
            intent = "policy"
        else:
            intent = "general"
        
        state["intent"] = intent
        print(f"✅ Intent classified as: {intent}")
        return state
    except Exception as e:
        print(f"❌ Intent classification error: {e}")
        state["intent"] = "general"
        return state


def tool_use_node(state: CustomerServiceState) -> CustomerServiceState:
    """Use appropriate tools based on intent"""
    print(f"🔧 Using tools for intent: {state.get('intent')}...")
    
    intent = state.get("intent", "general")
    user_query = state.get("user_query", "")
    messages = state.get("messages", [])
    
    # Add system message with context
    system_message = SystemMessage(content="""You are a helpful customer service agent for an online shopping store.
    You can help customers with:
    - Finding and learning about products
    - Checking order status and tracking
    - Processing returns and refunds
    - Answering questions about store policies
    
    Be friendly, professional, and helpful. Always use the available tools to get accurate information before responding.
    If you don't know something, be honest and offer to connect them with a human agent if needed.""")
    
    # Prepare messages for LLM
    llm_messages = [system_message] + messages[-5:]  # Last 5 messages for context
    
    try:
        # Get response from LLM with tool calling
        response = llm_with_tools.invoke(llm_messages)
        
        # Check if LLM wants to use tools
        if hasattr(response, 'tool_calls') and response.tool_calls:
            tool_results = []
            
            for tool_call in response.tool_calls:
                tool_name = tool_call.get("name", "")
                tool_args = tool_call.get("args", {})
                
                print(f"   Calling tool: {tool_name} with args: {tool_args}")
                
                # Execute tool
                if tool_name == "search_products":
                    result = search_products.invoke(tool_args)
                    state["products"] = result
                    tool_results.append(f"Found {len(result)} products matching your search.")
                    
                elif tool_name == "get_product_details":
                    result = get_product_details.invoke(tool_args)
                    if result:
                        state["products"] = [result]
                        tool_results.append(f"Product details retrieved: {result['name']} - ${result['price']}")
                    else:
                        tool_results.append("Product not found.")
                        
                elif tool_name == "get_order_status":
                    result = get_order_status.invoke(tool_args)
                    if result:
                        state["order_info"] = result
                        tool_results.append(f"Order status: {result.get('status', 'unknown')}")
                    else:
                        tool_results.append("Order not found.")
                        
                elif tool_name == "get_shipping_info":
                    result = get_shipping_info.invoke(tool_args)
                    if result:
                        state["order_info"] = result
                        tool_results.append(f"Shipping info retrieved for order {tool_args.get('order_id')}")
                    else:
                        tool_results.append("Shipping information not available.")
                        
                elif tool_name == "process_return_request":
                    result = process_return_request.invoke(tool_args)
                    tool_results.append(result.get("message", "Return request processed."))
                    
                elif tool_name == "get_store_policies":
                    result = get_store_policies.invoke({})
                    state["order_info"] = result  # Store in order_info for now
                    tool_results.append("Store policies retrieved.")
            
            # Add tool results to messages and get final response
            llm_messages.append(response)
            for tool_result in tool_results:
                llm_messages.append(AIMessage(content=tool_result))
            
            final_response = llm.invoke(llm_messages)
            state["agent_response"] = final_response.content if hasattr(final_response, 'content') else str(final_response)
        else:
            # No tools needed, use direct response
            state["agent_response"] = response.content if hasattr(response, 'content') else str(response)
        
        # Add agent response to messages
        state["messages"].append(AIMessage(content=state["agent_response"]))
        
        return state
    except Exception as e:
        error_msg = f"Tool use failed: {str(e)}"
        print(f"❌ {error_msg}")
        state["error"] = error_msg
        state["agent_response"] = "I apologize, but I encountered an error. Please try again or contact our support team."
        return state


def response_generation_node(state: CustomerServiceState) -> CustomerServiceState:
    """Generate a natural, helpful response to the user"""
    print("💬 Generating response...")
    
    # If response already generated in tool_use_node, return
    if state.get("agent_response"):
        return state
    
    user_query = state.get("user_query", "")
    intent = state.get("intent", "general")
    products = state.get("products")
    order_info = state.get("order_info")
    messages = state.get("messages", [])
    
    # Build context for response
    context_parts = []
    
    if products:
        products_text = "\n".join([
            f"- {p['name']} (${p['price']}): {p['description'][:100]}"
            for p in products[:3]
        ])
        context_parts.append(f"Relevant products:\n{products_text}")
    
    if order_info:
        context_parts.append(f"Order information: {order_info}")
    
    context = "\n\n".join(context_parts) if context_parts else "No specific context available."
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are a friendly and helpful customer service agent for an online shopping store.
        Based on the user's query and available information, provide a clear, helpful response.
        Be conversational, professional, and empathetic.
        If you have product information, present it clearly.
        If you have order information, explain it in a user-friendly way.
        Always offer additional help if needed."""),
        ("human", f"""User query: {user_query}
        
Intent: {intent}

Context:
{context}

Provide a helpful response to the user.""")
    ])
    
    try:
        chain = prompt | llm
        response = chain.invoke({})
        state["agent_response"] = response.content if hasattr(response, 'content') else str(response)
        state["messages"].append(AIMessage(content=state["agent_response"]))
        return state
    except Exception as e:
        error_msg = f"Response generation failed: {str(e)}"
        print(f"❌ {error_msg}")
        state["error"] = error_msg
        state["agent_response"] = "I apologize, but I'm having trouble processing your request. Please try again."
        return state

