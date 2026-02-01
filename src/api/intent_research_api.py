"""API router for intent research and email sending"""

from fastapi import APIRouter, HTTPException
from typing import List
from .models import IntentResearchRequest, IntentResearchResponse
from ..services.web_research import research_intent, format_email_summary
from ..services.email_service import email_service

router = APIRouter(prefix="/intent-research", tags=["Intent Research"])


@router.post("/research-and-send", response_model=IntentResearchResponse)
async def research_and_send(request: IntentResearchRequest):
    """
    Research information about an intent from the web and send a summary to email addresses.
    
    This endpoint:
    1. Searches the web for information about the provided intent
    2. Generates a formatted summary
    3. Sends the summary via email to all provided email addresses
    """
    try:
        # Research the intent
        print(f"🔍 Researching intent: {request.intent}")
        research_data = research_intent(request.intent)
        
        # Format the email summary
        html_summary = format_email_summary(research_data)
        
        # Send emails
        subject = f"📰 Research Summary: {request.intent}"
        text_content = f"Research Summary: {request.intent}\n\n" + \
                      research_data.get("summary", "")[:1000] + \
                      ("..." if len(research_data.get("summary", "")) > 1000 else "")
        
        try:
            success = email_service.send_email(
                to_emails=request.email_ids,
                subject=subject,
                html_content=html_summary,
                text_content=text_content
            )
            
            if success:
                return IntentResearchResponse(
                    success=True,
                    intent=request.intent,
                    message=f"Research completed and email sent successfully to {len(request.email_ids)} recipient(s)",
                    emails_sent=len(request.email_ids),
                    email_recipients=request.email_ids
                )
        except ValueError as e:
            # SMTP configuration or authentication error
            error_msg = str(e)
            return IntentResearchResponse(
                success=False,
                intent=request.intent,
                message=f"Research completed but email sending failed: {error_msg}",
                emails_sent=0,
                email_recipients=request.email_ids,
                error=error_msg
            )
            
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to research intent and send email: {str(e)}"
        )


@router.post("/research-only", response_model=dict)
async def research_only(intent: str):
    """
    Research information about an intent from the web without sending emails.
    Useful for testing or previewing the research results.
    """
    try:
        print(f"🔍 Researching intent: {intent}")
        research_data = research_intent(intent)
        
        return {
            "success": True,
            "intent": intent,
            "research_data": research_data
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to research intent: {str(e)}"
        )

