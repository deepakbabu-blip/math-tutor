"""Observability and analytics for the Reviewer Agent using Langfuse"""

import os
import time
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from collections import defaultdict
from dotenv import load_dotenv

# Try to import Langfuse
try:
    from langfuse import Langfuse
    from langfuse.decorators import langfuse_context, observe
    try:
        from langfuse.callback import CallbackHandler
        HAS_CALLBACK_HANDLER = True
    except ImportError:
        # Older versions of langfuse might not have CallbackHandler
        CallbackHandler = None
        HAS_CALLBACK_HANDLER = False
    HAS_LANGFUSE = True
except ImportError:
    HAS_LANGFUSE = False
    HAS_CALLBACK_HANDLER = False
    CallbackHandler = None
    Langfuse = None
    print("⚠️  Langfuse not installed. Install with: pip install langfuse")

load_dotenv()

# Initialize Langfuse client
langfuse_client = None
if HAS_LANGFUSE:
    langfuse_api_key = os.getenv("LANGFUSE_SECRET_KEY")
    langfuse_public_key = os.getenv("LANGFUSE_PUBLIC_KEY")
    langfuse_host = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")
    
    if langfuse_api_key and langfuse_public_key:
        try:
            langfuse_client = Langfuse(
                public_key=langfuse_public_key,
                secret_key=langfuse_api_key,
                host=langfuse_host
            )
            print("✅ Langfuse observability enabled")
        except Exception as e:
            print(f"⚠️  Failed to initialize Langfuse: {e}")
    else:
        print("ℹ️  Langfuse keys not configured. Set LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY in .env")

# In-memory metrics storage (for simple dashboard)
# In production, use a proper database
metrics_store = {
    "requests": [],
    "traces": {},  # Store detailed traces by trace_id
    "daily_stats": defaultdict(lambda: {
        "total_requests": 0,
        "successful_requests": 0,
        "failed_requests": 0,
        "total_latency_ms": 0,
        "total_tokens": 0,
        "avg_scores": defaultdict(list)
    })
}


def track_review_request(
    input_type: str,
    content_length: int,
    start_time: float,
    end_time: float,
    success: bool,
    error: Optional[str] = None,
    scores: Optional[Dict[str, float]] = None,
    trace_id: Optional[str] = None,
    spans: Optional[List[Dict[str, Any]]] = None,
    input_data: Optional[Any] = None,
    output_data: Optional[Any] = None
) -> Dict[str, Any]:
    """Track a review request for analytics"""
    
    latency_ms = (end_time - start_time) * 1000
    timestamp = datetime.now()
    date_key = timestamp.strftime("%Y-%m-%d")
    
    # Generate trace_id if not provided
    if not trace_id:
        trace_id = f"trace_{int(time.time() * 1000)}_{uuid.uuid4().hex[:8]}"
    
    # Store metrics
    request_data = {
        "timestamp": timestamp.isoformat(),
        "date": date_key,
        "input_type": input_type,  # "text", "url", "pdf"
        "content_length": content_length,
        "latency_ms": latency_ms,
        "success": success,
        "error": error,
        "scores": scores or {},
        "trace_id": trace_id
    }
    
    metrics_store["requests"].append(request_data)
    
    # Store detailed trace
    trace_data = {
        "trace_id": trace_id,
        "timestamp": timestamp.isoformat(),
        "input_type": input_type,
        "input_data": input_data,
        "output_data": output_data,
        "spans": spans or [],
        "start_time": start_time,
        "end_time": end_time,
        "latency_ms": latency_ms,
        "success": success,
        "error": error,
        "scores": scores or {},
        "content_length": content_length
    }
    metrics_store["traces"][trace_id] = trace_data
    
    # Update daily stats
    daily = metrics_store["daily_stats"][date_key]
    daily["total_requests"] += 1
    if success:
        daily["successful_requests"] += 1
    else:
        daily["failed_requests"] += 1
    daily["total_latency_ms"] += latency_ms
    
    # Aggregate scores
    if scores:
        for key, value in scores.items():
            daily["avg_scores"][key].append(value)
    
    # Keep only last 1000 requests in memory
    if len(metrics_store["requests"]) > 1000:
        metrics_store["requests"] = metrics_store["requests"][-1000:]
        # Also clean up old traces
        if len(metrics_store["traces"]) > 1000:
            # Remove oldest traces
            sorted_traces = sorted(
                metrics_store["traces"].items(),
                key=lambda x: x[1].get("timestamp", ""),
                reverse=True
            )
            metrics_store["traces"] = dict(sorted_traces[:1000])
    
    return request_data


def get_usage_metrics(days: int = 7) -> Dict[str, Any]:
    """Get usage metrics for the last N days"""
    
    cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    
    # Filter recent requests
    recent_requests = [
        r for r in metrics_store["requests"]
        if r["date"] >= cutoff_date
    ]
    
    if not recent_requests:
        return {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "success_rate": 0.0,
            "avg_latency_ms": 0.0,
            "total_by_type": {},
            "daily_breakdown": []
        }
    
    successful = [r for r in recent_requests if r["success"]]
    failed = [r for r in recent_requests if not r["success"]]
    
    # Group by input type
    by_type = defaultdict(int)
    for r in recent_requests:
        by_type[r["input_type"]] += 1
    
    # Daily breakdown
    daily_breakdown = []
    for date_key in sorted(set(r["date"] for r in recent_requests)):
        day_requests = [r for r in recent_requests if r["date"] == date_key]
        day_successful = [r for r in day_requests if r["success"]]
        day_latencies = [r["latency_ms"] for r in day_requests]
        
        daily_breakdown.append({
            "date": date_key,
            "total": len(day_requests),
            "successful": len(day_successful),
            "failed": len(day_requests) - len(day_successful),
            "avg_latency_ms": sum(day_latencies) / len(day_latencies) if day_latencies else 0
        })
    
    total_latency = sum(r["latency_ms"] for r in recent_requests)
    
    return {
        "total_requests": len(recent_requests),
        "successful_requests": len(successful),
        "failed_requests": len(failed),
        "success_rate": len(successful) / len(recent_requests) * 100 if recent_requests else 0,
        "avg_latency_ms": total_latency / len(recent_requests) if recent_requests else 0,
        "total_by_type": dict(by_type),
        "daily_breakdown": daily_breakdown
    }


def get_quality_metrics(days: int = 7) -> Dict[str, Any]:
    """Get quality metrics for the last N days"""
    
    cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    
    # Get requests with scores
    recent_requests = [
        r for r in metrics_store["requests"]
        if r["date"] >= cutoff_date and r["success"] and r.get("scores")
    ]
    
    if not recent_requests:
        return {
            "total_reviews": 0,
            "avg_scores": {},
            "score_distribution": {}
        }
    
    # Aggregate scores
    score_aggregates = defaultdict(list)
    for r in recent_requests:
        for key, value in r.get("scores", {}).items():
            if isinstance(value, (int, float)):
                score_aggregates[key].append(value)
    
    # Calculate averages
    avg_scores = {
        key: sum(values) / len(values)
        for key, values in score_aggregates.items()
    }
    
    # Score distribution (buckets)
    score_distribution = defaultdict(int)
    for r in recent_requests:
        overall_score = r.get("scores", {}).get("overall", 0)
        if overall_score >= 8.5:
            score_distribution["excellent"] += 1
        elif overall_score >= 7.0:
            score_distribution["good"] += 1
        elif overall_score >= 5.0:
            score_distribution["fair"] += 1
        else:
            score_distribution["poor"] += 1
    
    return {
        "total_reviews": len(recent_requests),
        "avg_scores": avg_scores,
        "score_distribution": dict(score_distribution)
    }


def get_langfuse_callback_handler() -> Optional[Any]:
    """Get Langfuse callback handler for tracing"""
    if HAS_LANGFUSE and HAS_CALLBACK_HANDLER and langfuse_client and CallbackHandler:
        try:
            return CallbackHandler(
                public_key=os.getenv("LANGFUSE_PUBLIC_KEY"),
                secret_key=os.getenv("LANGFUSE_SECRET_KEY"),
                host=os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")
            )
        except Exception as e:
            print(f"⚠️  Failed to create Langfuse callback handler: {e}")
            return None
    return None


def create_trace(name: str, metadata: Optional[Dict[str, Any]] = None) -> Optional[Any]:
    """Create a Langfuse trace"""
    if HAS_LANGFUSE and langfuse_client:
        try:
            trace = langfuse_client.trace(
                name=name,
                metadata=metadata or {}
            )
            return trace
        except Exception as e:
            print(f"⚠️  Failed to create Langfuse trace: {e}")
    return None


def create_span(trace: Any, name: str, metadata: Optional[Dict[str, Any]] = None) -> Optional[Any]:
    """Create a Langfuse span within a trace"""
    if HAS_LANGFUSE and langfuse_client and trace:
        try:
            span = trace.span(
                name=name,
                metadata=metadata or {}
            )
            return span
        except Exception as e:
            print(f"⚠️  Failed to create Langfuse span: {e}")
    return None


def score_generation(trace: Any, name: str, input_data: Any, output_data: Any, metadata: Optional[Dict[str, Any]] = None) -> Optional[Any]:
    """Score a generation in Langfuse"""
    if HAS_LANGFUSE and langfuse_client and trace:
        try:
            generation = trace.generation(
                name=name,
                input=input_data,
                output=output_data,
                metadata=metadata or {}
            )
            return generation
        except Exception as e:
            print(f"⚠️  Failed to create Langfuse generation: {e}")
    return None


def get_trace(trace_id: str) -> Optional[Dict[str, Any]]:
    """Get detailed trace information by trace_id"""
    return metrics_store["traces"].get(trace_id)


def get_recent_traces(limit: int = 50) -> List[Dict[str, Any]]:
    """Get recent traces sorted by timestamp"""
    traces = list(metrics_store["traces"].values())
    traces.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
    return traces[:limit]


def add_span_to_trace(trace_id: str, span_name: str, start_time: float, end_time: float, 
                      metadata: Optional[Dict[str, Any]] = None, error: Optional[str] = None):
    """Add a span to an existing trace"""
    if trace_id in metrics_store["traces"]:
        span = {
            "name": span_name,
            "start_time": start_time,
            "end_time": end_time,
            "duration_ms": (end_time - start_time) * 1000,
            "metadata": metadata or {},
            "error": error
        }
        if "spans" not in metrics_store["traces"][trace_id]:
            metrics_store["traces"][trace_id]["spans"] = []
        metrics_store["traces"][trace_id]["spans"].append(span)


