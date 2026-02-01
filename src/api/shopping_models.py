"""Pydantic models for shopping API"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, EmailStr


class Product(BaseModel):
    id: str
    name: str
    price: float
    description: str
    category: str
    stock: int
    rating: float
    image_url: Optional[str] = None


class CartItem(BaseModel):
    product_id: str
    quantity: int
    product: Optional[Product] = None


class Cart(BaseModel):
    items: List[CartItem] = []
    total: float = 0.0


class OrderItem(BaseModel):
    product_id: str
    product_name: str
    quantity: int
    price: float


class ShippingAddress(BaseModel):
    name: str
    street: str
    city: str
    state: str
    zip_code: str
    country: str = "USA"


class OrderRequest(BaseModel):
    items: List[OrderItem]
    shipping_address: ShippingAddress
    email: EmailStr
    payment_method: str = "credit_card"


class Order(BaseModel):
    order_id: str
    items: List[OrderItem]
    shipping_address: ShippingAddress
    email: str
    total: float
    status: str
    created_at: str
    tracking_number: Optional[str] = None
    estimated_delivery: Optional[str] = None


class CustomerServiceRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    customer_id: Optional[str] = None


class CustomerServiceResponse(BaseModel):
    response: str
    session_id: str
    intent: Optional[str] = None
    products: Optional[List[Product]] = None
    order_info: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

