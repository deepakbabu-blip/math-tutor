"""Pydantic models for subscription service"""

from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, Field, EmailStr, validator
from enum import Enum


class Frequency(str, Enum):
    """Email frequency options"""
    DAILY = "daily"
    WEEKLY = "weekly"
    BIWEEKLY = "biweekly"  # Every 2 weeks
    MONTHLY = "monthly"


class SubscriptionRequest(BaseModel):
    """Request model for creating a subscription"""
    intent: str = Field(..., description="The topic/intent to research and send updates about")
    email_ids: List[EmailStr] = Field(..., description="List of email addresses to send updates to", min_items=1)
    frequency: Optional[Frequency] = Field(default=Frequency.WEEKLY, description="How often to send email updates (defaults to weekly)")
    
    @validator('intent')
    def validate_intent(cls, v):
        if not v or not v.strip():
            raise ValueError("Intent cannot be empty")
        return v.strip()


class SubscriptionResponse(BaseModel):
    """Response model for subscription operations"""
    subscription_id: str
    intent: str
    email_ids: List[str]
    frequency: Frequency
    created_at: datetime
    last_sent: Optional[datetime] = None
    next_send: datetime
    status: str = "active"
    message: Optional[str] = None


class SubscriptionListResponse(BaseModel):
    """Response model for listing subscriptions"""
    subscriptions: List[SubscriptionResponse]
    total: int


class SubscriptionUpdateRequest(BaseModel):
    """Request model for updating a subscription"""
    intent: Optional[str] = None
    email_ids: Optional[List[EmailStr]] = None
    frequency: Optional[Frequency] = None
    status: Optional[str] = None  # "active" or "paused"
    
    @validator('intent')
    def validate_intent(cls, v):
        if v is not None and (not v or not v.strip()):
            raise ValueError("Intent cannot be empty")
        return v.strip() if v else None


class EmailSummaryRequest(BaseModel):
    """Request model for manually triggering an email summary"""
    subscription_id: str

