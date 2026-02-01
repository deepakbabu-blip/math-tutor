"""Shopping API endpoints"""

import uuid
from datetime import datetime
from typing import Dict, List
from fastapi import APIRouter, HTTPException
from .shopping_models import (
    Product, Cart, CartItem, Order, OrderRequest, 
    CustomerServiceRequest, CustomerServiceResponse
)
from ..agent.customer_service_tools import PRODUCTS_DATABASE, ORDERS_DATABASE
from ..agent.customer_service_graph import customer_service_agent
from ..agent.customer_service_state import CustomerServiceState

router = APIRouter(prefix="/api/shopping", tags=["shopping"])

# In-memory cart storage (in production, use database)
carts: Dict[str, Cart] = {}


@router.get("/products", response_model=List[Product])
async def get_products(category: str = None, search: str = None):
    """Get list of products, optionally filtered by category or search query"""
    products = PRODUCTS_DATABASE.copy()
    
    if category:
        products = [p for p in products if p["category"].lower() == category.lower()]
    
    if search:
        search_lower = search.lower()
        products = [
            p for p in products 
            if search_lower in p["name"].lower() or search_lower in p["description"].lower()
        ]
    
    return [Product(**p) for p in products]


@router.get("/products/{product_id}", response_model=Product)
async def get_product(product_id: str):
    """Get a specific product by ID"""
    for product in PRODUCTS_DATABASE:
        if product["id"] == product_id:
            return Product(**product)
    raise HTTPException(status_code=404, detail="Product not found")


@router.get("/cart/{cart_id}", response_model=Cart)
async def get_cart(cart_id: str):
    """Get cart contents"""
    if cart_id not in carts:
        carts[cart_id] = Cart()
    return carts[cart_id]


@router.post("/cart/{cart_id}/add", response_model=Cart)
async def add_to_cart(cart_id: str, item: CartItem):
    """Add item to cart"""
    if cart_id not in carts:
        carts[cart_id] = Cart()
    
    cart = carts[cart_id]
    
    # Find product
    product = None
    for p in PRODUCTS_DATABASE:
        if p["id"] == item.product_id:
            product = Product(**p)
            break
    
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    # Check if item already in cart
    existing_item = None
    for cart_item in cart.items:
        if cart_item.product_id == item.product_id:
            existing_item = cart_item
            break
    
    if existing_item:
        existing_item.quantity += item.quantity
    else:
        new_item = CartItem(
            product_id=item.product_id,
            quantity=item.quantity,
            product=product
        )
        cart.items.append(new_item)
    
    # Calculate total
    cart.total = sum(item.product.price * item.quantity for item in cart.items if item.product)
    
    return cart


@router.delete("/cart/{cart_id}/item/{product_id}", response_model=Cart)
async def remove_from_cart(cart_id: str, product_id: str):
    """Remove item from cart"""
    if cart_id not in carts:
        raise HTTPException(status_code=404, detail="Cart not found")
    
    cart = carts[cart_id]
    cart.items = [item for item in cart.items if item.product_id != product_id]
    
    # Recalculate total
    cart.total = sum(item.product.price * item.quantity for item in cart.items if item.product)
    
    return cart


@router.post("/orders", response_model=Order)
async def create_order(order_request: OrderRequest):
    """Create a new order"""
    # Calculate total
    total = sum(item.price * item.quantity for item in order_request.items)
    
    # Generate order ID
    order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"
    
    # Create order
    order = Order(
        order_id=order_id,
        items=order_request.items,
        shipping_address=order_request.shipping_address,
        email=order_request.email,
        total=total,
        status="confirmed",
        created_at=datetime.now().isoformat(),
        tracking_number=f"TRACK-{uuid.uuid4().hex[:12].upper()}",
        estimated_delivery="3-5 business days"
    )
    
    # Store order
    ORDERS_DATABASE[order_id] = {
        "order_id": order_id,
        "status": "confirmed",
        "items": [item.dict() for item in order_request.items],
        "shipping_address": order_request.shipping_address.dict(),
        "email": order_request.email,
        "total": total,
        "tracking_number": order.tracking_number,
        "carrier": "Standard Shipping",
        "estimated_delivery": order.estimated_delivery,
        "created_at": order.created_at
    }
    
    return order


@router.get("/orders/{order_id}", response_model=Order)
async def get_order(order_id: str):
    """Get order details"""
    if order_id not in ORDERS_DATABASE:
        raise HTTPException(status_code=404, detail="Order not found")
    
    order_data = ORDERS_DATABASE[order_id]
    
    from .shopping_models import OrderItem, ShippingAddress
    
    order = Order(
        order_id=order_data["order_id"],
        items=[OrderItem(**item) for item in order_data["items"]],
        shipping_address=ShippingAddress(**order_data["shipping_address"]),
        email=order_data["email"],
        total=order_data["total"],
        status=order_data["status"],
        created_at=order_data["created_at"],
        tracking_number=order_data.get("tracking_number"),
        estimated_delivery=order_data.get("estimated_delivery")
    )
    
    return order


@router.post("/customer-service/chat", response_model=CustomerServiceResponse)
async def customer_service_chat(request: CustomerServiceRequest):
    """Chat with the customer service AI agent"""
    import uuid
    from langchain_core.messages import HumanMessage
    
    # Get or create session ID
    session_id = request.session_id or str(uuid.uuid4())
    
    # Initialize state
    initial_state: CustomerServiceState = {
        "customer_id": request.customer_id,
        "customer_name": None,
        "customer_email": None,
        "messages": [HumanMessage(content=request.message)],
        "user_query": request.message,
        "agent_response": None,
        "intent": None,
        "products": None,
        "order_info": None,
        "error": None,
        "session_id": session_id
    }
    
    try:
        # Run the agent
        config = {"configurable": {"thread_id": session_id}}
        final_state = await customer_service_agent.ainvoke(initial_state, config)
        
        # Extract products and order info for response
        products = None
        if final_state.get("products"):
            products = [Product(**p) for p in final_state["products"]]
        
        return CustomerServiceResponse(
            response=final_state.get("agent_response") or "I'm here to help!",
            session_id=session_id,
            intent=final_state.get("intent"),
            products=products,
            order_info=final_state.get("order_info"),
            error=final_state.get("error")
        )
    except Exception as e:
        return CustomerServiceResponse(
            response="I apologize, but I encountered an error. Please try again.",
            session_id=session_id,
            error=str(e)
        )

