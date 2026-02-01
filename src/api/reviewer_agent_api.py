"""API endpoints for Reviewer Agent"""

from typing import Optional, List, Dict
from fastapi import APIRouter, HTTPException, UploadFile, File
from pydantic import BaseModel, Field
import os
import uuid
import tempfile
import shutil
import time

try:
    from ..agent.reviewer_agent_graph import reviewer_agent
    from ..agent.reviewer_agent_state import ReviewerAgentState
    from ..agent.observability import (
        track_review_request,
        create_trace,
        create_span,
        score_generation,
        get_langfuse_callback_handler
    )
except Exception as e:
    print(f"❌ Error importing reviewer agent: {e}")
    import traceback
    traceback.print_exc()
    raise


router = APIRouter(prefix="/reviewer", tags=["reviewer"])


class ReviewerRequest(BaseModel):
    """Request for article review"""
    article_text: Optional[str] = Field(None, description="Direct article text to review")
    article_url: Optional[str] = Field(None, description="URL of the article to review")


class ReviewerResponse(BaseModel):
    """Response from article review"""
    review_summary: str = Field(..., description="Overall review summary")
    strengths: List[str] = Field(default_factory=list, description="List of strengths")
    weaknesses: List[str] = Field(default_factory=list, description="List of weaknesses")
    improvements: List[str] = Field(default_factory=list, description="List of improvement suggestions")
    scores: Dict[str, float] = Field(default_factory=dict, description="Scores for different aspects")
    grammar_issues: List[str] = Field(default_factory=list, description="Grammar and spelling issues")
    style_suggestions: List[str] = Field(default_factory=list, description="Writing style suggestions")
    structure_feedback: str = Field(default="", description="Structure and organization feedback")
    content_suggestions: List[str] = Field(default_factory=list, description="Content enhancement suggestions")
    error: Optional[str] = Field(None, description="Error message if any")


@router.post("/review", response_model=ReviewerResponse)
async def review_article(request: ReviewerRequest):
    """Review an article from text or URL"""
    
    start_time = time.time()
    input_type = "url" if request.article_url else "text"
    content_length = len(request.article_text) if request.article_text else 0
    trace_id = None
    spans = []
    
    print(f"📝 Reviewer Agent: Received request for {input_type}")
    
    # Create Langfuse trace
    trace = create_trace(
        name="review_article",
        metadata={
            "input_type": input_type,
            "content_length": content_length
        }
    )
    if trace:
        trace_id = str(trace.id) if hasattr(trace, 'id') else None
    
    # Generate trace_id if not from Langfuse
    if not trace_id:
        import uuid
        trace_id = f"trace_{int(time.time() * 1000)}_{uuid.uuid4().hex[:8]}"
    
    try:
        # Track extract content span
        extract_start = time.time()
        extract_span = create_span(trace, "extract_content", {"input_type": input_type})
        
        # Initialize state
        initial_state: ReviewerAgentState = {
            "article_text": request.article_text,
            "article_url": request.article_url,
            "article_pdf": None,
            "content": None,
            "review_summary": None,
            "strengths": None,
            "weaknesses": None,
            "improvements": None,
            "scores": None,
            "grammar_issues": None,
            "style_suggestions": None,
            "structure_feedback": None,
            "content_suggestions": None,
            "messages": [],
            "error": None
        }
        
        # Run the agent
        agent_start = time.time()
        final_state = await reviewer_agent.ainvoke(initial_state)
        agent_end = time.time()
        
        # Track spans
        extract_end = time.time()
        spans.append({
            "name": "extract_content",
            "start_time": extract_start,
            "end_time": extract_end,
            "duration_ms": (extract_end - extract_start) * 1000,
            "metadata": {"input_type": input_type}
        })
        
        spans.append({
            "name": "agent_execution",
            "start_time": agent_start,
            "end_time": agent_end,
            "duration_ms": (agent_end - agent_start) * 1000,
            "metadata": {}
        })
        
        end_time = time.time()
        
        # Check for errors
        if final_state.get("error"):
            error_msg = final_state["error"]
            track_review_request(
                input_type=input_type,
                content_length=content_length,
                start_time=start_time,
                end_time=end_time,
                success=False,
                error=error_msg,
                trace_id=trace_id
            )
            raise HTTPException(
                status_code=500,
                detail=error_msg
            )
        
        # Validate required fields
        if not final_state.get("review_summary"):
            error_msg = "Review was not generated"
            track_review_request(
                input_type=input_type,
                content_length=content_length,
                start_time=start_time,
                end_time=end_time,
                success=False,
                error=error_msg,
                trace_id=trace_id
            )
            raise HTTPException(
                status_code=500,
                detail=error_msg
            )
        
        scores = final_state.get("scores") or {}
        
        # Prepare output data (truncated for storage)
        output_data = {
            "summary": final_state.get("review_summary", "")[:500],
            "scores": scores,
            "has_strengths": len(final_state.get("strengths") or []) > 0,
            "has_weaknesses": len(final_state.get("weaknesses") or []) > 0,
            "has_improvements": len(final_state.get("improvements") or []) > 0
        }
        
        # Prepare input data (truncated for storage)
        input_preview = request.article_text[:200] if request.article_text else None
        input_data = {
            "input_type": input_type,
            "content_length": content_length,
            "content_preview": input_preview,
            "url": request.article_url
        }
        
        # Track successful request with detailed trace
        track_review_request(
            input_type=input_type,
            content_length=content_length,
            start_time=start_time,
            end_time=end_time,
            success=True,
            scores=scores,
            trace_id=trace_id,
            spans=spans,
            input_data=input_data,
            output_data=output_data
        )
        
        # Score the generation in Langfuse
        if trace:
            score_generation(
                trace,
                "review_generation",
                {"input_type": input_type, "content_length": content_length},
                {"summary": final_state.get("review_summary", "")[:200], "scores": scores},
                {"latency_ms": (end_time - start_time) * 1000}
            )
        
        return ReviewerResponse(
            review_summary=final_state.get("review_summary", ""),
            strengths=final_state.get("strengths") or [],
            weaknesses=final_state.get("weaknesses") or [],
            improvements=final_state.get("improvements") or [],
            scores=scores,
            grammar_issues=final_state.get("grammar_issues") or [],
            style_suggestions=final_state.get("style_suggestions") or [],
            structure_feedback=final_state.get("structure_feedback") or "",
            content_suggestions=final_state.get("content_suggestions") or [],
            error=final_state.get("error")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        end_time = time.time()
        import traceback
        error_detail = str(e)
        error_traceback = traceback.format_exc()
        print(f"❌ Reviewer Agent API Error: {error_detail}")
        print(f"Full traceback:\n{error_traceback}")
        
        # Track failed request with trace
        input_preview = request.article_text[:200] if request.article_text else None
        input_data = {
            "input_type": input_type,
            "content_length": content_length,
            "content_preview": input_preview,
            "url": request.article_url
        }
        
        track_review_request(
            input_type=input_type,
            content_length=content_length,
            start_time=start_time,
            end_time=end_time,
            success=False,
            error=error_detail,
            trace_id=trace_id,
            spans=spans,
            input_data=input_data,
            output_data=None
        )
        
        raise HTTPException(
            status_code=500,
            detail=f"Failed to review article: {error_detail}"
        )


@router.post("/review-pdf", response_model=ReviewerResponse)
async def review_article_pdf(file: UploadFile = File(...)):
    """Review an article from uploaded PDF file"""
    
    start_time = time.time()
    input_type = "pdf"
    trace_id = None
    spans = []
    
    print(f"📝 Reviewer Agent: Received PDF file: {file.filename}")
    
    # Create Langfuse trace
    trace = create_trace(
        name="review_article_pdf",
        metadata={
            "input_type": "pdf",
            "filename": file.filename
        }
    )
    if trace:
        trace_id = str(trace.id) if hasattr(trace, 'id') else None
    
    # Generate trace_id if not from Langfuse
    if not trace_id:
        import uuid
        trace_id = f"trace_{int(time.time() * 1000)}_{uuid.uuid4().hex[:8]}"
    
    # Create temporary file to save PDF
    temp_dir = tempfile.gettempdir()
    temp_file_path = None
    
    try:
        # Save uploaded file to temporary location
        file_ext = os.path.splitext(file.filename)[1] if file.filename else ".pdf"
        temp_file_path = os.path.join(temp_dir, f"reviewer_agent_{uuid.uuid4().hex}{file_ext}")
        
        with open(temp_file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        print(f"📝 Reviewer Agent: Saved PDF to {temp_file_path}")
        
        # Track extract content span
        extract_start = time.time()
        extract_span = create_span(trace, "extract_content", {"input_type": "pdf"})
        
        # Initialize state
        initial_state: ReviewerAgentState = {
            "article_text": None,
            "article_url": None,
            "article_pdf": temp_file_path,
            "content": None,
            "review_summary": None,
            "strengths": None,
            "weaknesses": None,
            "improvements": None,
            "scores": None,
            "grammar_issues": None,
            "style_suggestions": None,
            "structure_feedback": None,
            "content_suggestions": None,
            "messages": [],
            "error": None
        }
        
        # Run the agent
        agent_start = time.time()
        final_state = await reviewer_agent.ainvoke(initial_state)
        agent_end = time.time()
        
        # Track spans
        extract_end = time.time()
        spans.append({
            "name": "extract_content",
            "start_time": extract_start,
            "end_time": extract_end,
            "duration_ms": (extract_end - extract_start) * 1000,
            "metadata": {"input_type": "pdf", "filename": file.filename}
        })
        
        spans.append({
            "name": "agent_execution",
            "start_time": agent_start,
            "end_time": agent_end,
            "duration_ms": (agent_end - agent_start) * 1000,
            "metadata": {}
        })
        
        end_time = time.time()
        
        # Clean up temporary file
        try:
            if os.path.exists(temp_file_path):
                os.remove(temp_file_path)
        except Exception as e:
            print(f"⚠️  Could not delete temp file: {e}")
        
        # Check for errors
        if final_state.get("error"):
            raise HTTPException(
                status_code=500,
                detail=final_state["error"]
            )
        
        # Validate required fields
        if not final_state.get("review_summary"):
            error_msg = "Review was not generated"
            track_review_request(
                input_type="pdf",
                content_length=0,
                start_time=start_time,
                end_time=end_time,
                success=False,
                error=error_msg,
                trace_id=trace_id,
                spans=spans,
                input_data={"input_type": "pdf", "filename": file.filename},
                output_data=None
            )
            raise HTTPException(
                status_code=500,
                detail=error_msg
            )
        
        scores = final_state.get("scores") or {}
        
        # Prepare output data
        output_data = {
            "summary": final_state.get("review_summary", "")[:500],
            "scores": scores,
            "has_strengths": len(final_state.get("strengths") or []) > 0,
            "has_weaknesses": len(final_state.get("weaknesses") or []) > 0,
            "has_improvements": len(final_state.get("improvements") or []) > 0
        }
        
        # Track successful request
        track_review_request(
            input_type="pdf",
            content_length=0,
            start_time=start_time,
            end_time=end_time,
            success=True,
            scores=scores,
            trace_id=trace_id,
            spans=spans,
            input_data={"input_type": "pdf", "filename": file.filename},
            output_data=output_data
        )
        
        return ReviewerResponse(
            review_summary=final_state.get("review_summary", ""),
            strengths=final_state.get("strengths") or [],
            weaknesses=final_state.get("weaknesses") or [],
            improvements=final_state.get("improvements") or [],
            scores=scores,
            grammar_issues=final_state.get("grammar_issues") or [],
            style_suggestions=final_state.get("style_suggestions") or [],
            structure_feedback=final_state.get("structure_feedback") or "",
            content_suggestions=final_state.get("content_suggestions") or [],
            error=final_state.get("error")
        )
        
    except HTTPException:
        # Clean up on error
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
            except:
                pass
        raise
    except Exception as e:
        end_time = time.time()
        # Clean up on error
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
            except:
                pass
        
        import traceback
        error_detail = str(e)
        error_traceback = traceback.format_exc()
        print(f"❌ Reviewer Agent API Error: {error_detail}")
        print(f"Full traceback:\n{error_traceback}")
        
        # Track failed request
        track_review_request(
            input_type="pdf",
            content_length=0,
            start_time=start_time,
            end_time=end_time,
            success=False,
            error=error_detail,
            trace_id=trace_id,
            spans=spans,
            input_data={"input_type": "pdf", "filename": file.filename or "unknown"},
            output_data=None
        )
        
        raise HTTPException(
            status_code=500,
            detail=f"Failed to review article PDF: {error_detail}"
        )


@router.get("/health")
async def health():
    """Health check for reviewer agent"""
    return {"status": "healthy", "service": "reviewer-agent"}


@router.get("/metrics/usage")
async def get_usage_metrics(days: int = 7):
    """Get usage metrics for the reviewer agent"""
    from ..agent.observability import get_usage_metrics
    return get_usage_metrics(days=days)


@router.get("/metrics/quality")
async def get_quality_metrics(days: int = 7):
    """Get quality metrics for the reviewer agent"""
    from ..agent.observability import get_quality_metrics
    return get_quality_metrics(days=days)


@router.get("/metrics/summary")
async def get_metrics_summary(days: int = 7):
    """Get combined metrics summary"""
    from ..agent.observability import get_usage_metrics, get_quality_metrics
    usage = get_usage_metrics(days=days)
    quality = get_quality_metrics(days=days)
    return {
        "usage": usage,
        "quality": quality,
        "period_days": days
    }


@router.get("/traces")
async def get_traces(limit: int = 50):
    """Get recent traces"""
    from ..agent.observability import get_recent_traces
    traces = get_recent_traces(limit=limit)
    return {
        "traces": traces,
        "total": len(traces)
    }


@router.get("/traces/{trace_id}")
async def get_trace_detail(trace_id: str):
    """Get detailed trace information"""
    from ..agent.observability import get_trace
    trace = get_trace(trace_id)
    if not trace:
        raise HTTPException(status_code=404, detail=f"Trace {trace_id} not found")
    return trace

