"""Pydantic models for API requests and responses"""

from typing import Optional, List, Dict
from pydantic import BaseModel, Field


class GenerateRequest(BaseModel):
    """Request model for blog generation"""
    topic: Optional[str] = Field(
        None,
        description="Optional topic hint. If not provided, agent will auto-discover trending topics"
    )
    auto_discover: bool = Field(
        True,
        description="Whether to auto-discover trending topics if no topic is provided"
    )


class WordCounts(BaseModel):
    """Word count information"""
    blog: int
    summary: int


class GenerateResponse(BaseModel):
    """Response model for blog generation"""
    topic: str
    blog: str
    summary: str
    hashtags: List[str]
    word_counts: WordCounts
    error: Optional[str] = None


class TopicInfo(BaseModel):
    """Information about a trending topic"""
    title: str
    content: str
    url: Optional[str] = None
    score: Optional[float] = None


class TopicsResponse(BaseModel):
    """Response model for trending topics"""
    topics: List[TopicInfo]


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    version: str


class IntentResearchRequest(BaseModel):
    """Request model for intent research and email sending"""
    intent: str = Field(
        ...,
        description="The intent/topic to research from the web"
    )
    email_ids: List[str] = Field(
        ...,
        min_items=1,
        description="List of email addresses to send the summary to"
    )


class IntentResearchResponse(BaseModel):
    """Response model for intent research"""
    success: bool
    intent: str
    message: str
    emails_sent: int
    email_recipients: List[str]
    error: Optional[str] = None


