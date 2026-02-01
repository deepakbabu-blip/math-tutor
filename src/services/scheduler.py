"""Scheduler service for periodic email sending"""

import time
import threading
from datetime import datetime
from typing import Optional, Dict

from .subscription_storage import storage
from .web_research import research_intent, format_email_summary
from .email_service import email_service


class SubscriptionScheduler:
    """Scheduler for sending subscription emails"""
    
    def __init__(self, check_interval: int = 60):
        """
        Initialize scheduler.
        
        Args:
            check_interval: How often to check for due subscriptions (in seconds)
        """
        self.check_interval = check_interval
        self.running = False
        self.thread: Optional[threading.Thread] = None
    
    def start(self):
        """Start the scheduler"""
        if self.running:
            return
        
        self.running = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        print(f"✅ Subscription scheduler started (checking every {self.check_interval}s)")
    
    def stop(self):
        """Stop the scheduler"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        print("⏹️  Subscription scheduler stopped")
    
    def _run(self):
        """Main scheduler loop"""
        while self.running:
            try:
                self._process_due_subscriptions()
            except Exception as e:
                print(f"❌ Error in scheduler: {str(e)}")
            
            time.sleep(self.check_interval)
    
    def _process_due_subscriptions(self):
        """Process all subscriptions that are due"""
        due_subscriptions = storage.get_due_subscriptions()
        
        if not due_subscriptions:
            return
        
        print(f"📧 Processing {len(due_subscriptions)} due subscription(s)...")
        
        for subscription in due_subscriptions:
            try:
                self._send_subscription_email(subscription)
            except Exception as e:
                print(f"❌ Failed to process subscription {subscription.get('subscription_id')}: {str(e)}")
    
    def _send_subscription_email(self, subscription: Dict):
        """Send email for a single subscription"""
        subscription_id = subscription["subscription_id"]
        intent = subscription["intent"]
        email_ids = subscription["email_ids"]
        
        print(f"🔍 Researching: {intent}")
        
        # Research the intent
        research_data = research_intent(intent)
        
        # Format email summary
        html_summary = format_email_summary(research_data)
        
        # Send email
        success = email_service.send_subscription_summary(
            to_emails=email_ids,
            intent=intent,
            html_summary=html_summary
        )
        
        if success:
            # Mark as sent and update next_send
            storage.mark_sent(subscription_id)
            print(f"✅ Email sent for subscription: {intent}")
        else:
            print(f"⚠️  Email sending failed for subscription: {intent}")
    
    def send_now(self, subscription_id: str) -> bool:
        """
        Manually trigger email sending for a subscription.
        
        Returns:
            True if successful, False otherwise
        """
        subscription = storage.get_subscription(subscription_id)
        if not subscription:
            return False
        
        if subscription.get("status") != "active":
            print(f"⚠️  Subscription {subscription_id} is not active")
            return False
        
        try:
            self._send_subscription_email(subscription)
            return True
        except Exception as e:
            print(f"❌ Failed to send email: {str(e)}")
            return False


# Global scheduler instance
scheduler = SubscriptionScheduler()

