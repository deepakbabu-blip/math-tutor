"""Email service for sending emails using Resend API"""

import os
from typing import List, Optional

# Try to import Resend
try:
    import resend
    RESEND_AVAILABLE = True
except ImportError:
    RESEND_AVAILABLE = False
    resend = None


class EmailService:
    """Service for sending emails using Resend API"""
    
    def __init__(self):
        self.resend_api_key = os.getenv("RESEND_API_KEY", "")
        self.from_email = os.getenv("FROM_EMAIL", "onboarding@resend.dev")
        
        if RESEND_AVAILABLE and self.resend_api_key:
            try:
                resend.api_key = self.resend_api_key
                # Initialize Emails client
                from resend.emails._emails import Emails
                self.emails_client = Emails()
                self.resend_initialized = True
            except Exception as e:
                print(f"⚠️  Failed to initialize Resend: {str(e)}")
                self.resend_initialized = False
                self.emails_client = None
        else:
            self.resend_initialized = False
            self.emails_client = None
        
    def send_email(
        self,
        to_emails: List[str],
        subject: str,
        html_content: str,
        text_content: Optional[str] = None
    ) -> bool:
        """
        Send email to multiple recipients using Resend API.
        
        Args:
            to_emails: List of recipient email addresses
            subject: Email subject
            html_content: HTML email content
            text_content: Plain text email content (optional)
            
        Returns:
            True if successful, False otherwise
        """
        if not RESEND_AVAILABLE:
            error_msg = (
                "Resend package not installed. "
                "Please install it with: pip install resend\n"
                "See INTENT_RESEARCH_README.md for setup instructions."
            )
            print(f"⚠️  {error_msg}")
            raise ValueError(error_msg)
        
        if not self.resend_api_key:
            error_msg = (
                "Resend API key not configured. "
                "Please set RESEND_API_KEY in your .env file.\n"
                "Get your API key from: https://resend.com/api-keys"
            )
            print(f"⚠️  {error_msg}")
            raise ValueError(error_msg)
        
        if not self.resend_initialized:
            error_msg = (
                "Failed to initialize Resend client. "
                "Please check your RESEND_API_KEY in .env file."
            )
            print(f"⚠️  {error_msg}")
            raise ValueError(error_msg)
        
        try:
            # Resend supports sending to multiple recipients
            # Send to all recipients in one call
            email_params = {
                "from": self.from_email,
                "to": to_emails,  # Resend accepts a list
                "subject": subject,
                "html": html_content
            }
            
            # Add text content if provided
            if text_content:
                email_params["text"] = text_content
            
            response = self.emails_client.send(email_params)
            
            # Resend Python SDK returns a response object with 'id' attribute on success
            # Handle both dict and object responses
            email_id = None
            if hasattr(response, 'id'):
                email_id = response.id
            elif isinstance(response, dict):
                email_id = response.get('id')
            elif hasattr(response, 'get'):
                email_id = response.get('id')
            
            if email_id:
                print(f"✅ Email sent successfully to {len(to_emails)} recipient(s) via Resend")
                print(f"   Email ID: {email_id}")
                return True
            else:
                error_msg = f"Unexpected response from Resend: {response}"
                print(f"❌ {error_msg}")
                raise ValueError(error_msg)
            
        except Exception as e:
            error_msg = f"Failed to send email via Resend: {str(e)}"
            print(f"❌ {error_msg}")
            raise ValueError(error_msg)
    
    def send_subscription_summary(
        self,
        to_emails: List[str],
        intent: str,
        html_summary: str
    ) -> bool:
        """
        Send subscription summary email.
        
        Args:
            to_emails: List of recipient email addresses
            intent: The intent/topic being summarized
            html_summary: HTML formatted summary
            
        Returns:
            True if successful, False otherwise
        """
        subject = f"📰 Update on: {intent}"
        text_content = f"Update on {intent}\n\n" + html_summary.replace('<br>', '\n').replace('</p>', '\n').replace('<p>', '')
        
        return self.send_email(to_emails, subject, html_summary, text_content)


# Global email service instance
email_service = EmailService()
