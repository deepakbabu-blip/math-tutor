"""FastAPI server for LinkedIn blog generator agent and Shopping site"""

import os
from pathlib import Path
from typing import Dict, Any
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager

from .models import (
    GenerateRequest,
    GenerateResponse,
    TopicsResponse,
    TopicInfo,
    HealthResponse,
    WordCounts
)
from .shopping_api import router as shopping_router
from .math_tutor_api import router as math_tutor_router
from .subscription_api import router as subscription_router
from .intent_research_api import router as intent_research_router
from .blog_review_api import router as blog_review_router
from .reviewer_agent_api import router as reviewer_agent_router
from ..agent.graph import agent
from ..agent.state import AgentState
from ..agent.tools import search_trending_ai_topics
from ..agent.config import setup_langsmith
from .. import __version__

# Setup LangSmith on import
setup_langsmith()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup/shutdown"""
    # Startup
    print("🚀 Starting Agentforce Platform...")
    print(f"Version: {__version__}")
    
    # Check for required environment variables
    if not os.getenv("OPENAI_API_KEY"):
        print("⚠️  WARNING: OPENAI_API_KEY not set. Some agents will not work without it.")
    else:
        api_key = os.getenv("OPENAI_API_KEY", "")
        if api_key and not api_key.startswith("your_key"):
            print(f"✅ OpenAI API key configured: {api_key[:15]}...")
    
    # Show math tutor model info
    try:
        from ..agent.math_tutor_nodes import llm
        model_name = llm.model_name if hasattr(llm, 'model_name') else getattr(llm, 'model', 'unknown')
        print(f"📚 Math Tutor using model: {model_name}")
    except:
        pass
    
    # Start subscription scheduler
    try:
        from ..services.scheduler import scheduler
        scheduler.start()
    except Exception as e:
        print(f"⚠️  Failed to start subscription scheduler: {e}")
    
    yield
    
    # Shutdown scheduler
    try:
        from ..services.scheduler import scheduler
        scheduler.stop()
    except:
        pass
    
    # Shutdown
    print("👋 Shutting down...")


# Create FastAPI app
app = FastAPI(
    title="Agentforce Platform - Blog Generator & Shopping Site",
    description="AI agent platform with blog generation and online shopping with AI customer service",
    version=__version__,
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify allowed origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(shopping_router)
app.include_router(math_tutor_router)
app.include_router(subscription_router)
app.include_router(intent_research_router)
app.include_router(blog_review_router)
app.include_router(reviewer_agent_router)

# Mount static files for UI
# Try multiple paths to find static directory (works in both dev and production)
static_dir = None
possible_paths = [
    Path(__file__).parent.parent.parent / "static",  # From src/api/main.py -> src -> root -> static
    Path("/app/static"),  # Docker container path
    Path("./static"),  # Current directory
    Path("../static"),  # Parent directory
    Path("static"),  # Relative to current working directory
]

for path in possible_paths:
    if path.exists() and path.is_dir():
        static_dir = path
        print(f"✅ Found static directory at: {static_dir}")
        break

if static_dir and static_dir.exists():
    try:
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
        print(f"✅ Mounted static files from: {static_dir}")
    except Exception as e:
        print(f"⚠️  Failed to mount static files: {e}")
else:
    print(f"⚠️  Static directory not found. Tried paths: {possible_paths}")

# Always register routes, even if static_dir is None (will return 404 with helpful message)
    
# Redirect root to static index.html
@app.get("/")
async def root():
    from fastapi.responses import FileResponse
    if static_dir and static_dir.exists():
        index_file = static_dir / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
    return {
        "name": "Agentforce Platform - Blog Generator & Shopping Site",
        "version": __version__,
        "endpoints": {
            "ui": "/static/index.html",
            "shop": "/shop",
            "math_tutor": "/math-tutor",
            "math_tutor_api": "/math-tutor/chat (POST)",
            "subscriptions": "/subscriptions",
            "subscriptions_ui": "/subscriptions-ui",
            "intent_research": "/intent-research/research-and-send (POST)",
            "intent_research_ui": "/intent-research-ui",
            "blog_review": "/blog-review/review (POST)",
            "blog_review_pdf": "/blog-review/review-pdf (POST)",
            "blog_review_ui": "/blog-review-ui",
            "reviewer_agent": "/reviewer/review (POST)",
            "reviewer_agent_pdf": "/reviewer/review-pdf (POST)",
            "reviewer_ui": "/reviewer-ui",
            "reviewer_dashboard": "/reviewer-dashboard",
            "reviewer_metrics": "/reviewer/metrics/summary (GET)",
            "math_tutor_dashboard": "/math-tutor-dashboard",
            "math_tutor_metrics": "/math-tutor/metrics/summary (GET)",
            "health": "/health",
            "generate": "/generate (POST)",
            "topics": "/topics (GET)",
            "docs": "/docs"
        }
    }

# Shopping site route
@app.get("/shop")
async def shop():
    from fastapi.responses import FileResponse
    if not static_dir or not static_dir.exists():
        raise HTTPException(status_code=404, detail="Static files not found. Static dir not configured.")
    shop_file = static_dir / "shop.html"
    if shop_file.exists():
        return FileResponse(str(shop_file))
    raise HTTPException(status_code=404, detail=f"Shopping site not found at: {shop_file}")

# Math tutor route - ALWAYS register this route
@app.get("/math-tutor")
async def math_tutor():
    from fastapi.responses import FileResponse
    if not static_dir or not static_dir.exists():
        raise HTTPException(
            status_code=500, 
            detail=f"Static directory not found. Tried: {possible_paths}. Current working directory: {os.getcwd()}"
        )
    tutor_file = static_dir / "math_tutor.html"
    if tutor_file.exists():
        return FileResponse(str(tutor_file))
    # Debug: log the issue
    print(f"⚠️  Math tutor file not found at: {tutor_file}")
    print(f"⚠️  Static dir: {static_dir}")
    print(f"⚠️  Static dir exists: {static_dir.exists() if static_dir else False}")
    if static_dir and static_dir.exists():
        print(f"⚠️  Static dir contents: {list(static_dir.iterdir())}")
    raise HTTPException(
        status_code=404, 
        detail=f"Math tutor file not found. Static dir: {static_dir}, File: {tutor_file}, CWD: {os.getcwd()}"
    )
    
# Subscriptions UI route
@app.get("/subscriptions-ui")
async def subscriptions_ui():
    from fastapi.responses import FileResponse
    if not static_dir or not static_dir.exists():
        raise HTTPException(status_code=404, detail="Static files not found")
    subscriptions_file = static_dir / "subscriptions.html"
    if subscriptions_file.exists():
        return FileResponse(str(subscriptions_file))
    raise HTTPException(status_code=404, detail="Subscriptions UI not found")

# Intent Research UI route
@app.get("/intent-research-ui")
async def intent_research_ui():
    from fastapi.responses import FileResponse
    if not static_dir or not static_dir.exists():
        raise HTTPException(status_code=404, detail="Static files not found")
    intent_file = static_dir / "intent_research.html"
    if intent_file.exists():
        return FileResponse(str(intent_file))
    raise HTTPException(status_code=404, detail="Intent Research UI not found")

# Blog Review UI route
@app.get("/blog-review-ui")
async def blog_review_ui():
    from fastapi.responses import FileResponse
    if not static_dir or not static_dir.exists():
        raise HTTPException(status_code=404, detail="Static files not found")
    blog_review_file = static_dir / "blog_review.html"
    if blog_review_file.exists():
        return FileResponse(str(blog_review_file))
    raise HTTPException(status_code=404, detail="Blog Review UI not found")

# Reviewer Agent UI route
@app.get("/reviewer-ui")
async def reviewer_ui():
    from fastapi.responses import FileResponse
    if not static_dir or not static_dir.exists():
        raise HTTPException(status_code=404, detail="Static files not found")
    reviewer_file = static_dir / "reviewer_agent.html"
    if reviewer_file.exists():
        return FileResponse(str(reviewer_file))
    raise HTTPException(status_code=404, detail="Reviewer Agent UI not found")

# Reviewer Dashboard route
@app.get("/reviewer-dashboard")
async def reviewer_dashboard():
    from fastapi.responses import FileResponse
    if not static_dir or not static_dir.exists():
        raise HTTPException(status_code=404, detail="Static files not found")
    dashboard_file = static_dir / "reviewer_dashboard.html"
    if dashboard_file.exists():
        return FileResponse(str(dashboard_file))
    raise HTTPException(status_code=404, detail="Reviewer Dashboard not found")

# Math Tutor Dashboard route - ALWAYS register this route
@app.get("/math-tutor-dashboard")
async def math_tutor_dashboard():
    from fastapi.responses import FileResponse
    if not static_dir or not static_dir.exists():
        raise HTTPException(
            status_code=500,
            detail=f"Static directory not found. Tried: {possible_paths}. CWD: {os.getcwd()}"
        )
    dashboard_file = static_dir / "math_tutor_dashboard.html"
    if dashboard_file.exists():
        return FileResponse(str(dashboard_file))
    raise HTTPException(
        status_code=404,
        detail=f"Math Tutor Dashboard not found. Static dir: {static_dir}, File: {dashboard_file}"
    )


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    return HealthResponse(
        status="healthy",
        version=__version__
    )

@app.get("/test")
async def test_route():
    """Simple test route to verify routes are working"""
    return {
        "message": "Routes are working!",
        "version": __version__,
        "math_tutor_route": "/math-tutor",
        "debug_route": "/debug/static"
    }

@app.get("/debug/static")
async def debug_static():
    """Debug endpoint to check static file configuration"""
    import os
    from pathlib import Path
    
    # Try to find static directory
    debug_paths = []
    for path in possible_paths:
        exists = path.exists() if path else False
        debug_paths.append({
            "path": str(path),
            "exists": exists,
            "is_dir": path.is_dir() if exists else False
        })
    
    result = {
        "static_dir": str(static_dir) if static_dir else None,
        "static_dir_exists": static_dir.exists() if static_dir else False,
        "cwd": os.getcwd(),
        "possible_paths": debug_paths,
        "math_tutor_exists": (static_dir / "math_tutor.html").exists() if static_dir else False,
    }
    
    if static_dir and static_dir.exists():
        try:
            result["static_files"] = [f.name for f in static_dir.iterdir() if f.is_file()]
        except Exception as e:
            result["static_files_error"] = str(e)
    else:
        result["static_files"] = []
    
    return result


@app.get("/topics", response_model=TopicsResponse)
async def get_trending_topics():
    """Get list of currently trending AI topics"""
    try:
        topics_data = search_trending_ai_topics.invoke({})
        topics = [
            TopicInfo(
                title=t.get("title", "Unknown"),
                content=t.get("content", "")[:500],
                url=t.get("url"),
                score=t.get("score")
            )
            for t in topics_data
        ]
        return TopicsResponse(topics=topics)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch topics: {str(e)}")


@app.post("/generate", response_model=GenerateResponse)
async def generate_blog(request: GenerateRequest):
    """Generate a LinkedIn blog post and summary on a trending AI topic"""
    
    # Initialize state
    initial_state: AgentState = {
        "topic": request.topic if request.topic else None,
        "topic_info": None,
        "trending_topics": None,
        "blog_content": None,
        "summary_post": None,
        "hashtags": None,
        "messages": [],
        "error": None,
        "word_counts": None
    }
    
    try:
        # Run the agent
        import uuid
        thread_id = str(uuid.uuid4())
        config = {"configurable": {"thread_id": thread_id}}
        
        # Use ainvoke for async execution
        final_state = await agent.ainvoke(initial_state, config)
        
        # Check for errors
        if final_state.get("error"):
            raise HTTPException(
                status_code=500,
                detail=f"Agent error: {final_state['error']}"
            )
        
        # Validate required fields
        if not final_state.get("blog_content"):
            raise HTTPException(
                status_code=500,
                detail="Blog content was not generated"
            )
        
        if not final_state.get("summary_post"):
            raise HTTPException(
                status_code=500,
                detail="Summary post was not generated"
            )
        
        # Build response - handle None values safely
        word_counts = final_state.get("word_counts") or {}
        hashtags = final_state.get("hashtags") or []
        
        return GenerateResponse(
            topic=final_state.get("topic") or "Unknown",
            blog=final_state.get("blog_content") or "",
            summary=final_state.get("summary_post") or "",
            hashtags=hashtags if isinstance(hashtags, list) else [],
            word_counts=WordCounts(
                blog=word_counts.get("blog", 0) if isinstance(word_counts, dict) else 0,
                summary=word_counts.get("summary", 0) if isinstance(word_counts, dict) else 0
            ),
            error=final_state.get("error")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate blog: {str(e)}"
        )



