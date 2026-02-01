"""API endpoints for Blog Review agent"""

from typing import Optional, List, Dict
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
import os
import uuid
import tempfile
import shutil

try:
    from ..agent.blog_review_graph import blog_review_agent
    from ..agent.blog_review_state import BlogReviewState
except Exception as e:
    print(f"❌ Error importing blog review agent: {e}")
    import traceback
    traceback.print_exc()
    raise


router = APIRouter(prefix="/blog-review", tags=["blog-review"])


class BlogReviewRequest(BaseModel):
    """Request for blog review"""
    blog_url: Optional[str] = Field(None, description="URL of the blog/article to review")
    blog_content: Optional[str] = Field(None, description="Direct blog content (alternative to URL/PDF)")


class BlogReviewResponse(BaseModel):
    """Response from blog review"""
    review_summary: str = Field(..., description="Overall review summary")
    strengths: List[str] = Field(default_factory=list, description="List of strengths")
    weaknesses: List[str] = Field(default_factory=list, description="List of weaknesses")
    recommendations: List[str] = Field(default_factory=list, description="List of improvement recommendations")
    score: Dict[str, float] = Field(default_factory=dict, description="Scores for different aspects")
    error: Optional[str] = Field(None, description="Error message if any")


@router.post("/review", response_model=BlogReviewResponse)
async def review_blog(request: BlogReviewRequest):
    """Review a blog/article from URL or direct content"""
    
    print(f"📝 Blog Review: Received request for URL: {request.blog_url or 'direct content'}")
    
    try:
        # Initialize state
        initial_state: BlogReviewState = {
            "blog_url": request.blog_url,
            "blog_pdf": None,
            "blog_content": request.blog_content,
            "review_summary": None,
            "strengths": None,
            "weaknesses": None,
            "recommendations": None,
            "score": None,
            "messages": [],
            "error": None
        }
        
        # Run the agent
        final_state = await blog_review_agent.ainvoke(initial_state)
        
        # Check for errors
        if final_state.get("error"):
            raise HTTPException(
                status_code=500,
                detail=final_state["error"]
            )
        
        # Validate required fields
        if not final_state.get("review_summary"):
            raise HTTPException(
                status_code=500,
                detail="Review was not generated"
            )
        
        return BlogReviewResponse(
            review_summary=final_state.get("review_summary", ""),
            strengths=final_state.get("strengths") or [],
            weaknesses=final_state.get("weaknesses") or [],
            recommendations=final_state.get("recommendations") or [],
            score=final_state.get("score") or {},
            error=final_state.get("error")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_detail = str(e)
        error_traceback = traceback.format_exc()
        print(f"❌ Blog Review API Error: {error_detail}")
        print(f"Full traceback:\n{error_traceback}")
        
        raise HTTPException(
            status_code=500,
            detail=f"Failed to review blog: {error_detail}"
        )


@router.post("/review-pdf", response_model=BlogReviewResponse)
async def review_blog_pdf(file: UploadFile = File(...)):
    """Review a blog/article from uploaded PDF file"""
    
    print(f"📝 Blog Review: Received PDF file: {file.filename}")
    
    # Create temporary file to save PDF
    temp_dir = tempfile.gettempdir()
    temp_file_path = None
    
    try:
        # Save uploaded file to temporary location
        file_ext = os.path.splitext(file.filename)[1] if file.filename else ".pdf"
        temp_file_path = os.path.join(temp_dir, f"blog_review_{uuid.uuid4().hex}{file_ext}")
        
        with open(temp_file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        print(f"📝 Blog Review: Saved PDF to {temp_file_path}")
        
        # Initialize state
        initial_state: BlogReviewState = {
            "blog_url": None,
            "blog_pdf": temp_file_path,
            "blog_content": None,
            "review_summary": None,
            "strengths": None,
            "weaknesses": None,
            "recommendations": None,
            "score": None,
            "messages": [],
            "error": None
        }
        
        # Run the agent
        final_state = await blog_review_agent.ainvoke(initial_state)
        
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
            raise HTTPException(
                status_code=500,
                detail="Review was not generated"
            )
        
        return BlogReviewResponse(
            review_summary=final_state.get("review_summary", ""),
            strengths=final_state.get("strengths") or [],
            weaknesses=final_state.get("weaknesses") or [],
            recommendations=final_state.get("recommendations") or [],
            score=final_state.get("score") or {},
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
        # Clean up on error
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
            except:
                pass
        
        import traceback
        error_detail = str(e)
        error_traceback = traceback.format_exc()
        print(f"❌ Blog Review API Error: {error_detail}")
        print(f"Full traceback:\n{error_traceback}")
        
        raise HTTPException(
            status_code=500,
            detail=f"Failed to review blog PDF: {error_detail}"
        )


@router.get("/health")
async def health():
    """Health check for blog review"""
    return {"status": "healthy", "service": "blog-review"}

