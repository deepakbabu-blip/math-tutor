"""API router for subscription service"""

from fastapi import APIRouter, HTTPException
from typing import List
from datetime import datetime

from .subscription_models import (
    SubscriptionRequest,
    SubscriptionResponse,
    SubscriptionListResponse,
    SubscriptionUpdateRequest,
    EmailSummaryRequest,
    Frequency
)
from ..services.subscription_storage import storage
from ..services.scheduler import scheduler

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])


@router.post("", response_model=SubscriptionResponse, status_code=201)
async def create_subscription(request: SubscriptionRequest):
    """Create a new subscription"""
    try:
        # Use provided frequency or default to weekly
        frequency = request.frequency if request.frequency else Frequency.WEEKLY
        subscription = storage.create_subscription(
            intent=request.intent,
            email_ids=[email for email in request.email_ids],
            frequency=frequency
        )
        
        return SubscriptionResponse(
            subscription_id=subscription["subscription_id"],
            intent=subscription["intent"],
            email_ids=subscription["email_ids"],
            frequency=Frequency(subscription["frequency"]),
            created_at=datetime.fromisoformat(subscription["created_at"]),
            last_sent=datetime.fromisoformat(subscription["last_sent"]) if subscription.get("last_sent") else None,
            next_send=datetime.fromisoformat(subscription["next_send"]),
            status=subscription["status"],
            message="Subscription created successfully"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create subscription: {str(e)}")


@router.get("", response_model=SubscriptionListResponse)
async def list_subscriptions(status: str = None):
    """List all subscriptions, optionally filtered by status"""
    try:
        subscriptions = storage.get_all_subscriptions(status=status)
        
        subscription_responses = [
            SubscriptionResponse(
                subscription_id=sub["subscription_id"],
                intent=sub["intent"],
                email_ids=sub["email_ids"],
                frequency=Frequency(sub["frequency"]),
                created_at=datetime.fromisoformat(sub["created_at"]),
                last_sent=datetime.fromisoformat(sub["last_sent"]) if sub.get("last_sent") else None,
                next_send=datetime.fromisoformat(sub["next_send"]),
                status=sub["status"]
            )
            for sub in subscriptions
        ]
        
        return SubscriptionListResponse(
            subscriptions=subscription_responses,
            total=len(subscription_responses)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list subscriptions: {str(e)}")


@router.get("/{subscription_id}", response_model=SubscriptionResponse)
async def get_subscription(subscription_id: str):
    """Get a specific subscription by ID"""
    subscription = storage.get_subscription(subscription_id)
    if not subscription:
        raise HTTPException(status_code=404, detail="Subscription not found")
    
    return SubscriptionResponse(
        subscription_id=subscription["subscription_id"],
        intent=subscription["intent"],
        email_ids=subscription["email_ids"],
        frequency=Frequency(subscription["frequency"]),
        created_at=datetime.fromisoformat(subscription["created_at"]),
        last_sent=datetime.fromisoformat(subscription["last_sent"]) if subscription.get("last_sent") else None,
        next_send=datetime.fromisoformat(subscription["next_send"]),
        status=subscription["status"]
    )


@router.put("/{subscription_id}", response_model=SubscriptionResponse)
async def update_subscription(subscription_id: str, request: SubscriptionUpdateRequest):
    """Update a subscription"""
    subscription = storage.get_subscription(subscription_id)
    if not subscription:
        raise HTTPException(status_code=404, detail="Subscription not found")
    
    try:
        frequency = Frequency(request.frequency) if request.frequency else None
        
        updated = storage.update_subscription(
            subscription_id=subscription_id,
            intent=request.intent,
            email_ids=[email for email in request.email_ids] if request.email_ids else None,
            frequency=frequency,
            status=request.status
        )
        
        if not updated:
            raise HTTPException(status_code=500, detail="Failed to update subscription")
        
        return SubscriptionResponse(
            subscription_id=updated["subscription_id"],
            intent=updated["intent"],
            email_ids=updated["email_ids"],
            frequency=Frequency(updated["frequency"]),
            created_at=datetime.fromisoformat(updated["created_at"]),
            last_sent=datetime.fromisoformat(updated["last_sent"]) if updated.get("last_sent") else None,
            next_send=datetime.fromisoformat(updated["next_send"]),
            status=updated["status"],
            message="Subscription updated successfully"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update subscription: {str(e)}")


@router.delete("/{subscription_id}", status_code=204)
async def delete_subscription(subscription_id: str):
    """Delete a subscription"""
    if not storage.delete_subscription(subscription_id):
        raise HTTPException(status_code=404, detail="Subscription not found")


@router.post("/{subscription_id}/send-now", response_model=dict)
async def send_subscription_now(subscription_id: str):
    """Manually trigger email sending for a subscription"""
    success = scheduler.send_now(subscription_id)
    if not success:
        raise HTTPException(status_code=404, detail="Subscription not found or failed to send")
    
    return {"message": "Email sent successfully", "subscription_id": subscription_id}

