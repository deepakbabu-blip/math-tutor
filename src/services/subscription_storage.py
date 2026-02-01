"""Storage service for managing subscriptions"""

import json
import os
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from uuid import uuid4
import threading

from ..api.subscription_models import Frequency


class SubscriptionStorage:
    """Storage service for subscriptions using JSON file"""
    
    def __init__(self, storage_path: str = "subscriptions.json"):
        self.storage_path = Path(storage_path)
        self.lock = threading.Lock()
        self._ensure_storage_file()
    
    def _ensure_storage_file(self):
        """Ensure storage file exists"""
        if not self.storage_path.exists():
            with open(self.storage_path, 'w') as f:
                json.dump({"subscriptions": []}, f, indent=2)
    
    def _load_subscriptions(self) -> Dict[str, Any]:
        """Load subscriptions from file"""
        with self.lock:
            try:
                with open(self.storage_path, 'r') as f:
                    return json.load(f)
            except (FileNotFoundError, json.JSONDecodeError):
                return {"subscriptions": []}
    
    def _save_subscriptions(self, data: Dict[str, Any]):
        """Save subscriptions to file"""
        with self.lock:
            with open(self.storage_path, 'w') as f:
                json.dump(data, f, indent=2)
    
    def create_subscription(
        self,
        intent: str,
        email_ids: List[str],
        frequency: Frequency
    ) -> Dict[str, Any]:
        """
        Create a new subscription.
        
        Returns:
            Subscription dictionary with generated ID
        """
        data = self._load_subscriptions()
        
        subscription = {
            "subscription_id": str(uuid4()),
            "intent": intent,
            "email_ids": email_ids,
            "frequency": frequency.value,
            "created_at": datetime.now().isoformat(),
            "last_sent": None,
            "next_send": self._calculate_next_send(datetime.now(), frequency).isoformat(),
            "status": "active"
        }
        
        data["subscriptions"].append(subscription)
        self._save_subscriptions(data)
        
        return subscription
    
    def get_subscription(self, subscription_id: str) -> Optional[Dict[str, Any]]:
        """Get subscription by ID"""
        data = self._load_subscriptions()
        for sub in data["subscriptions"]:
            if sub["subscription_id"] == subscription_id:
                return sub
        return None
    
    def get_all_subscriptions(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get all subscriptions, optionally filtered by status"""
        data = self._load_subscriptions()
        subscriptions = data["subscriptions"]
        
        if status:
            subscriptions = [s for s in subscriptions if s.get("status") == status]
        
        return subscriptions
    
    def update_subscription(
        self,
        subscription_id: str,
        intent: Optional[str] = None,
        email_ids: Optional[List[str]] = None,
        frequency: Optional[Frequency] = None,
        status: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Update subscription"""
        data = self._load_subscriptions()
        
        for sub in data["subscriptions"]:
            if sub["subscription_id"] == subscription_id:
                if intent is not None:
                    sub["intent"] = intent
                if email_ids is not None:
                    sub["email_ids"] = email_ids
                if frequency is not None:
                    sub["frequency"] = frequency.value
                    # Recalculate next_send if frequency changed
                    if sub.get("last_sent"):
                        last_sent = datetime.fromisoformat(sub["last_sent"])
                    else:
                        last_sent = datetime.fromisoformat(sub["created_at"])
                    sub["next_send"] = self._calculate_next_send(last_sent, frequency).isoformat()
                if status is not None:
                    sub["status"] = status
                
                self._save_subscriptions(data)
                return sub
        
        return None
    
    def delete_subscription(self, subscription_id: str) -> bool:
        """Delete subscription"""
        data = self._load_subscriptions()
        original_count = len(data["subscriptions"])
        
        data["subscriptions"] = [
            s for s in data["subscriptions"]
            if s["subscription_id"] != subscription_id
        ]
        
        if len(data["subscriptions"]) < original_count:
            self._save_subscriptions(data)
            return True
        return False
    
    def mark_sent(self, subscription_id: str) -> bool:
        """Mark subscription as sent and update next_send"""
        data = self._load_subscriptions()
        
        for sub in data["subscriptions"]:
            if sub["subscription_id"] == subscription_id:
                now = datetime.now()
                sub["last_sent"] = now.isoformat()
                
                frequency = Frequency(sub["frequency"])
                sub["next_send"] = self._calculate_next_send(now, frequency).isoformat()
                
                self._save_subscriptions(data)
                return True
        
        return False
    
    def get_due_subscriptions(self) -> List[Dict[str, Any]]:
        """Get subscriptions that are due to be sent"""
        subscriptions = self.get_all_subscriptions(status="active")
        now = datetime.now()
        due = []
        
        for sub in subscriptions:
            next_send_str = sub.get("next_send")
            if next_send_str:
                try:
                    next_send = datetime.fromisoformat(next_send_str)
                    if next_send <= now:
                        due.append(sub)
                except (ValueError, TypeError):
                    continue
        
        return due
    
    def _calculate_next_send(self, from_time: datetime, frequency: Frequency) -> datetime:
        """Calculate next send time based on frequency"""
        if frequency == Frequency.DAILY:
            return from_time + timedelta(days=1)
        elif frequency == Frequency.WEEKLY:
            return from_time + timedelta(weeks=1)
        elif frequency == Frequency.BIWEEKLY:
            return from_time + timedelta(weeks=2)
        elif frequency == Frequency.MONTHLY:
            return from_time + timedelta(days=30)
        else:
            return from_time + timedelta(days=1)


# Global storage instance
storage = SubscriptionStorage()

