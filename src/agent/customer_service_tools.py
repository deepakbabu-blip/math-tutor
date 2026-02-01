"""Tools for customer service agent"""

import os
from typing import List, Dict, Any, Optional
from langchain_core.tools import tool

# Mock product database (in production, this would connect to a real database)
PRODUCTS_DATABASE = [
    {
        "id": "1",
        "name": "Wireless Bluetooth Headphones",
        "price": 79.99,
        "description": "Premium noise-cancelling headphones with 30-hour battery life",
        "category": "Electronics",
        "stock": 45,
        "rating": 4.5
    },
    {
        "id": "2",
        "name": "Smart Fitness Watch",
        "price": 199.99,
        "description": "Track your fitness with heart rate monitoring and GPS",
        "category": "Electronics",
        "stock": 32,
        "rating": 4.7
    },
    {
        "id": "3",
        "name": "Organic Coffee Beans",
        "price": 24.99,
        "description": "Premium organic coffee beans, 1lb bag",
        "category": "Food & Beverage",
        "stock": 120,
        "rating": 4.8
    },
    {
        "id": "4",
        "name": "Yoga Mat Premium",
        "price": 39.99,
        "description": "Non-slip yoga mat with carrying strap",
        "category": "Fitness",
        "stock": 67,
        "rating": 4.6
    },
    {
        "id": "5",
        "name": "Laptop Stand Adjustable",
        "price": 49.99,
        "description": "Ergonomic aluminum laptop stand with height adjustment",
        "category": "Office",
        "stock": 28,
        "rating": 4.4
    },
    {
        "id": "6",
        "name": "Wireless Mouse",
        "price": 29.99,
        "description": "Ergonomic wireless mouse with long battery life",
        "category": "Electronics",
        "stock": 89,
        "rating": 4.3
    },
    {
        "id": "7",
        "name": "Running Shoes",
        "price": 89.99,
        "description": "Lightweight running shoes with cushioned sole",
        "category": "Fitness",
        "stock": 54,
        "rating": 4.5
    },
    {
        "id": "8",
        "name": "Backpack Laptop",
        "price": 59.99,
        "description": "Water-resistant backpack with laptop compartment",
        "category": "Accessories",
        "stock": 41,
        "rating": 4.6
    }
]

# Mock orders database
ORDERS_DATABASE = {}


@tool
def search_products(query: str, category: Optional[str] = None) -> List[Dict[str, Any]]:
    """Search for products by name, description, or category.
    
    Args:
        query: Search query (product name or keywords)
        category: Optional category filter (Electronics, Food & Beverage, Fitness, Office, Accessories)
        
    Returns:
        List of matching products with details
    """
    query_lower = query.lower()
    results = []
    
    for product in PRODUCTS_DATABASE:
        # Filter by category if provided
        if category and product["category"].lower() != category.lower():
            continue
            
        # Search in name, description, and category
        if (query_lower in product["name"].lower() or 
            query_lower in product["description"].lower() or
            query_lower in product["category"].lower()):
            results.append(product)
    
    return results[:10]  # Limit to 10 results


@tool
def get_product_details(product_id: str) -> Optional[Dict[str, Any]]:
    """Get detailed information about a specific product.
    
    Args:
        product_id: The product ID
        
    Returns:
        Product details or None if not found
    """
    for product in PRODUCTS_DATABASE:
        if product["id"] == product_id:
            return product
    return None


@tool
def get_order_status(order_id: str, email: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Get the status of an order.
    
    Args:
        order_id: The order ID
        email: Optional customer email for verification
        
    Returns:
        Order information including status, items, and shipping details
    """
    # In production, this would query a real database
    # For demo purposes, we'll return mock data
    if order_id in ORDERS_DATABASE:
        return ORDERS_DATABASE[order_id]
    
    # Return a sample order structure if order not found
    return {
        "order_id": order_id,
        "status": "not_found",
        "message": "Order not found. Please verify the order ID."
    }


@tool
def get_shipping_info(order_id: str) -> Optional[Dict[str, Any]]:
    """Get shipping information for an order.
    
    Args:
        order_id: The order ID
        
    Returns:
        Shipping details including tracking number and estimated delivery
    """
    order = get_order_status.invoke({"order_id": order_id})
    if order and order.get("status") != "not_found":
        return {
            "order_id": order_id,
            "tracking_number": order.get("tracking_number", "N/A"),
            "carrier": order.get("carrier", "Standard Shipping"),
            "estimated_delivery": order.get("estimated_delivery", "3-5 business days"),
            "shipping_address": order.get("shipping_address", "N/A")
        }
    return None


@tool
def process_return_request(order_id: str, reason: str) -> Dict[str, Any]:
    """Process a return request for an order.
    
    Args:
        order_id: The order ID
        reason: Reason for return
        
    Returns:
        Return request confirmation with instructions
    """
    return {
        "return_id": f"RET-{order_id}",
        "status": "initiated",
        "message": f"Return request has been initiated for order {order_id}. You will receive a return label via email within 24 hours.",
        "instructions": "Please package the item securely and use the provided return label. Refund will be processed within 5-7 business days after we receive the item."
    }


@tool
def get_store_policies() -> Dict[str, Any]:
    """Get store policies including shipping, returns, and refunds.
    
    Returns:
        Dictionary containing store policies
    """
    return {
        "shipping": {
            "standard": "3-5 business days, $5.99",
            "express": "1-2 business days, $12.99",
            "free_shipping": "Free shipping on orders over $50"
        },
        "returns": {
            "window": "30 days from delivery",
            "condition": "Items must be unused and in original packaging",
            "process": "Initiate return through customer service or your account"
        },
        "refunds": {
            "processing_time": "5-7 business days after we receive returned item",
            "method": "Refunded to original payment method"
        },
        "warranty": {
            "electronics": "1 year manufacturer warranty",
            "other": "30-day satisfaction guarantee"
        }
    }

