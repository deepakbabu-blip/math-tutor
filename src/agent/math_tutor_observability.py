"""Observability and analytics for the Math Tutor Agent"""

import os
import time
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from collections import defaultdict
from dotenv import load_dotenv

load_dotenv()

# In-memory metrics storage for math tutor
math_tutor_metrics = {
    "sessions": [],
    "interactions": [],
    "traces": {},  # Store detailed traces by interaction_id/thread_id
    "daily_stats": defaultdict(lambda: {
        "total_sessions": 0,
        "total_interactions": 0,
        "problems_solved": 0,
        "total_attempts": 0,
        "avg_attempts_per_problem": 0.0,
        "topics": defaultdict(int),
        "help_levels": defaultdict(int),
        "satisfaction_signals": {
            "positive": 0,
            "neutral": 0,
            "negative": 0
        }
    })
}


def track_math_tutor_interaction(
    thread_id: str,
    student_message: str,
    tutor_response: str,
    start_time: float,
    end_time: float,
    attempts: int,
    help_level: str,
    topic: Optional[str] = None,
    is_correct: Optional[bool] = None,
    is_new_session: bool = False
) -> Dict[str, Any]:
    """Track a math tutor interaction for analytics"""
    
    latency_ms = (end_time - start_time) * 1000
    timestamp = datetime.now()
    date_key = timestamp.strftime("%Y-%m-%d")
    
    # Detect satisfaction signals from tutor response
    satisfaction = detect_satisfaction_signal(tutor_response)
    
    # Detect if problem was solved (correct answer detected)
    problem_solved = is_correct if is_correct is not None else False
    
    # Detect topic from message
    detected_topic = topic or detect_topic(student_message)
    
    # Generate interaction_id for trace
    interaction_id = f"interaction_{int(time.time() * 1000)}_{uuid.uuid4().hex[:8]}"
    
    # Store interaction
    interaction_data = {
        "interaction_id": interaction_id,
        "timestamp": timestamp.isoformat(),
        "date": date_key,
        "thread_id": thread_id,
        "student_message": student_message[:200],  # Truncate for storage
        "tutor_response": tutor_response[:500],  # Truncate for storage
        "latency_ms": latency_ms,
        "attempts": attempts,
        "help_level": help_level,
        "topic": detected_topic,
        "is_correct": is_correct,
        "problem_solved": problem_solved,
        "satisfaction": satisfaction
    }
    
    math_tutor_metrics["interactions"].append(interaction_data)
    
    # Store detailed trace
    trace_data = {
        "interaction_id": interaction_id,
        "thread_id": thread_id,
        "timestamp": timestamp.isoformat(),
        "date": date_key,
        "student_message": student_message,
        "tutor_response": tutor_response,
        "start_time": start_time,
        "end_time": end_time,
        "latency_ms": latency_ms,
        "attempts": attempts,
        "help_level": help_level,
        "topic": detected_topic,
        "is_correct": is_correct,
        "problem_solved": problem_solved,
        "satisfaction": satisfaction,
        "is_new_session": is_new_session
    }
    math_tutor_metrics["traces"][interaction_id] = trace_data
    
    # Track session if new
    if is_new_session:
        session_data = {
            "session_id": thread_id,
            "start_time": timestamp.isoformat(),
            "date": date_key,
            "first_topic": detected_topic
        }
        math_tutor_metrics["sessions"].append(session_data)
    
    # Update daily stats
    daily = math_tutor_metrics["daily_stats"][date_key]
    if is_new_session:
        daily["total_sessions"] += 1
    daily["total_interactions"] += 1
    if problem_solved:
        daily["problems_solved"] += 1
    daily["total_attempts"] += attempts
    daily["topics"][detected_topic] += 1
    daily["help_levels"][help_level] += 1
    daily["satisfaction_signals"][satisfaction] += 1
    
    # Calculate average attempts per problem
    if daily["problems_solved"] > 0:
        daily["avg_attempts_per_problem"] = daily["total_attempts"] / daily["problems_solved"]
    
    # Keep only last 2000 interactions in memory
    if len(math_tutor_metrics["interactions"]) > 2000:
        math_tutor_metrics["interactions"] = math_tutor_metrics["interactions"][-2000:]
        # Also clean up old traces
        if len(math_tutor_metrics["traces"]) > 2000:
            sorted_traces = sorted(
                math_tutor_metrics["traces"].items(),
                key=lambda x: x[1].get("timestamp", ""),
                reverse=True
            )
            math_tutor_metrics["traces"] = dict(sorted_traces[:2000])
    
    # Keep only last 500 sessions
    if len(math_tutor_metrics["sessions"]) > 500:
        math_tutor_metrics["sessions"] = math_tutor_metrics["sessions"][-500:]
    
    return interaction_data


def detect_satisfaction_signal(response: str) -> str:
    """Detect student satisfaction from tutor response"""
    response_lower = response.lower()
    
    # Positive signals
    positive_keywords = [
        "excellent", "great job", "awesome", "correct", "right", 
        "well done", "perfect", "fantastic", "amazing", "wonderful",
        "you got it", "that's right", "yes!", "congratulations"
    ]
    
    # Negative signals
    negative_keywords = [
        "not quite", "incorrect", "wrong", "try again", "not right",
        "that's not it", "close but", "almost", "not exactly"
    ]
    
    for keyword in positive_keywords:
        if keyword in response_lower:
            return "positive"
    
    for keyword in negative_keywords:
        if keyword in response_lower:
            return "negative"
    
    return "neutral"


def detect_topic(message: str) -> str:
    """Detect math topic from student message"""
    message_lower = message.lower()
    
    # Calculus topics (check first as they're more specific)
    if any(word in message_lower for word in ["derivative", "differentiate", "d/dx", "f'", "f'(x)", "chain rule", "product rule", "quotient rule"]):
        return "calculus_derivatives"
    elif any(word in message_lower for word in ["integral", "integrate", "∫", "antiderivative", "area under curve"]):
        return "calculus_integrals"
    elif any(word in message_lower for word in ["limit", "lim", "approaches", "convergence", "divergence"]):
        return "calculus_limits"
    elif any(word in message_lower for word in ["calculus", "calc"]):
        return "calculus_general"
    
    # Pre-Calculus topics
    elif any(word in message_lower for word in ["logarithm", "log", "ln", "exponential", "e^x"]):
        return "precalc_logarithms"
    elif any(word in message_lower for word in ["sequence", "series", "arithmetic", "geometric", "convergence"]):
        return "precalc_sequences"
    elif any(word in message_lower for word in ["function", "domain", "range", "inverse", "composition"]):
        return "precalc_functions"
    
    # Trigonometry
    elif any(word in message_lower for word in ["sine", "cosine", "tangent", "sin", "cos", "tan", "trig", "trigonometry", "unit circle", "radian", "degree"]):
        return "trigonometry"
    
    # Geometry
    elif any(word in message_lower for word in ["triangle", "circle", "angle", "area", "volume", "perimeter", "pythagorean", "theorem", "proof", "congruent", "similar"]):
        return "geometry"
    
    # Algebra
    elif any(word in message_lower for word in ["quadratic", "polynomial", "factor", "solve", "equation", "inequality", "system", "linear", "slope", "intercept"]):
        return "algebra"
    
    # Statistics and Probability
    elif any(word in message_lower for word in ["statistics", "probability", "mean", "median", "mode", "standard deviation", "variance", "distribution"]):
        return "statistics"
    
    # Basic arithmetic topics
    elif any(word in message_lower for word in ["fraction", "1/", "numerator", "denominator"]):
        return "fractions"
    elif any(word in message_lower for word in ["ratio", "proportion", ":"]):
        return "ratios"
    elif any(word in message_lower for word in ["negative", "-", "integer", "below zero"]):
        return "integers"
    elif any(word in message_lower for word in ["+", "plus", "add", "addition"]):
        return "addition"
    elif any(word in message_lower for word in ["-", "minus", "subtract", "subtraction"]):
        return "subtraction"
    elif any(word in message_lower for word in ["×", "*", "times", "multiply", "multiplication"]):
        return "multiplication"
    elif any(word in message_lower for word in ["÷", "/", "divide", "division"]):
        return "division"
    else:
        return "general"


def get_math_tutor_usage_metrics(days: int = 7) -> Dict[str, Any]:
    """Get usage metrics for the math tutor"""
    
    cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    
    # Filter recent interactions
    recent_interactions = [
        i for i in math_tutor_metrics["interactions"]
        if i["date"] >= cutoff_date
    ]
    
    # Filter recent sessions
    recent_sessions = [
        s for s in math_tutor_metrics["sessions"]
        if s["date"] >= cutoff_date
    ]
    
    if not recent_interactions:
        return {
            "total_sessions": 0,
            "total_interactions": 0,
            "problems_solved": 0,
            "avg_attempts_per_problem": 0.0,
            "avg_latency_ms": 0.0,
            "topics_distribution": {},
            "help_levels_distribution": {},
            "daily_breakdown": []
        }
    
    # Calculate metrics
    problems_solved = sum(1 for i in recent_interactions if i.get("problem_solved"))
    total_attempts = sum(i.get("attempts", 0) for i in recent_interactions)
    total_latency = sum(i.get("latency_ms", 0) for i in recent_interactions)
    
    # Topic distribution
    topics_dist = defaultdict(int)
    for i in recent_interactions:
        topics_dist[i.get("topic", "general")] += 1
    
    # Help level distribution
    help_levels_dist = defaultdict(int)
    for i in recent_interactions:
        help_levels_dist[i.get("help_level", "hint")] += 1
    
    # Daily breakdown
    daily_breakdown = []
    for date_key in sorted(set(i["date"] for i in recent_interactions)):
        day_interactions = [i for i in recent_interactions if i["date"] == date_key]
        day_sessions = [s for s in recent_sessions if s["date"] == date_key]
        day_solved = sum(1 for i in day_interactions if i.get("problem_solved"))
        day_attempts = sum(i.get("attempts", 0) for i in day_interactions)
        day_latency = sum(i.get("latency_ms", 0) for i in day_interactions)
        
        daily_breakdown.append({
            "date": date_key,
            "sessions": len(day_sessions),
            "interactions": len(day_interactions),
            "problems_solved": day_solved,
            "avg_attempts": day_attempts / len(day_interactions) if day_interactions else 0,
            "avg_latency_ms": day_latency / len(day_interactions) if day_interactions else 0
        })
    
    avg_attempts = total_attempts / problems_solved if problems_solved > 0 else 0
    
    return {
        "total_sessions": len(recent_sessions),
        "total_interactions": len(recent_interactions),
        "problems_solved": problems_solved,
        "avg_attempts_per_problem": round(avg_attempts, 2),
        "avg_latency_ms": round(total_latency / len(recent_interactions), 2) if recent_interactions else 0,
        "topics_distribution": dict(topics_dist),
        "help_levels_distribution": dict(help_levels_dist),
        "daily_breakdown": daily_breakdown
    }


def get_math_tutor_quality_metrics(days: int = 7) -> Dict[str, Any]:
    """Get quality metrics for the math tutor"""
    
    cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    
    recent_interactions = [
        i for i in math_tutor_metrics["interactions"]
        if i["date"] >= cutoff_date
    ]
    
    if not recent_interactions:
        return {
            "total_interactions": 0,
            "satisfaction_distribution": {},
            "success_rate": 0.0,
            "avg_attempts_before_success": 0.0,
            "help_level_effectiveness": {}
        }
    
    # Satisfaction distribution
    satisfaction_dist = defaultdict(int)
    for i in recent_interactions:
        satisfaction_dist[i.get("satisfaction", "neutral")] += 1
    
    # Success rate
    correct_count = sum(1 for i in recent_interactions if i.get("is_correct") is True)
    success_rate = (correct_count / len(recent_interactions)) * 100 if recent_interactions else 0
    
    # Average attempts before success
    success_interactions = [i for i in recent_interactions if i.get("problem_solved")]
    avg_attempts_before_success = 0.0
    if success_interactions:
        total_attempts_for_success = sum(i.get("attempts", 0) for i in success_interactions)
        avg_attempts_before_success = total_attempts_for_success / len(success_interactions)
    
    # Help level effectiveness (success rate by help level)
    help_level_effectiveness = {}
    for help_level in ["hint", "worked_example"]:
        level_interactions = [i for i in recent_interactions if i.get("help_level") == help_level]
        if level_interactions:
            level_success = sum(1 for i in level_interactions if i.get("problem_solved"))
            help_level_effectiveness[help_level] = {
                "total": len(level_interactions),
                "successful": level_success,
                "success_rate": (level_success / len(level_interactions)) * 100
            }
    
    return {
        "total_interactions": len(recent_interactions),
        "satisfaction_distribution": dict(satisfaction_dist),
        "success_rate": round(success_rate, 2),
        "avg_attempts_before_success": round(avg_attempts_before_success, 2),
        "help_level_effectiveness": help_level_effectiveness
    }


def get_math_tutor_satisfaction_metrics(days: int = 7) -> Dict[str, Any]:
    """Get student satisfaction metrics"""
    
    cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    
    recent_interactions = [
        i for i in math_tutor_metrics["interactions"]
        if i["date"] >= cutoff_date
    ]
    
    if not recent_interactions:
        return {
            "total_interactions": 0,
            "satisfaction_score": 0.0,
            "satisfaction_breakdown": {},
            "trend": "stable"
        }
    
    # Calculate satisfaction score (positive = +1, neutral = 0, negative = -1)
    satisfaction_scores = {
        "positive": 1,
        "neutral": 0,
        "negative": -1
    }
    
    total_score = 0
    for i in recent_interactions:
        satisfaction = i.get("satisfaction", "neutral")
        total_score += satisfaction_scores.get(satisfaction, 0)
    
    # Normalize to 0-100 scale
    max_possible_score = len(recent_interactions)
    satisfaction_score = ((total_score + max_possible_score) / (2 * max_possible_score)) * 100 if max_possible_score > 0 else 50
    
    # Satisfaction breakdown
    satisfaction_breakdown = defaultdict(int)
    for i in recent_interactions:
        satisfaction_breakdown[i.get("satisfaction", "neutral")] += 1
    
    # Trend (simplified - compare last 3 days vs previous 3 days)
    if len(recent_interactions) > 10:
        recent_days = [i for i in recent_interactions if i["date"] >= (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%d")]
        older_days = [i for i in recent_interactions if i["date"] < (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%d")]
        
        if recent_days and older_days:
            recent_positive = sum(1 for i in recent_days if i.get("satisfaction") == "positive")
            older_positive = sum(1 for i in older_days if i.get("satisfaction") == "positive")
            recent_rate = recent_positive / len(recent_days) if recent_days else 0
            older_rate = older_positive / len(older_days) if older_days else 0
            
            if recent_rate > older_rate + 0.1:
                trend = "improving"
            elif recent_rate < older_rate - 0.1:
                trend = "declining"
            else:
                trend = "stable"
        else:
            trend = "stable"
    else:
        trend = "stable"
    
    return {
        "total_interactions": len(recent_interactions),
        "satisfaction_score": round(satisfaction_score, 2),
        "satisfaction_breakdown": dict(satisfaction_breakdown),
        "trend": trend,
        "score_explanation": {
            "formula": "Score = ((sum(positive=+1, neutral=0, negative=-1) + total_interactions) / (2 * total_interactions)) * 100",
            "description": "Each interaction is scored: positive = +1, neutral = 0, negative = -1. The sum is normalized to a 0-100 scale where 100 = all positive, 50 = all neutral, 0 = all negative.",
            "example": f"With {len(recent_interactions)} interactions: {satisfaction_breakdown.get('positive', 0)} positive, {satisfaction_breakdown.get('neutral', 0)} neutral, {satisfaction_breakdown.get('negative', 0)} negative → Score = {round(satisfaction_score, 2)}"
        }
    }


def get_math_tutor_trace(interaction_id: str) -> Optional[Dict[str, Any]]:
    """Get detailed trace for a specific interaction"""
    return math_tutor_metrics["traces"].get(interaction_id)


def get_math_tutor_recent_traces(limit: int = 50) -> List[Dict[str, Any]]:
    """Get recent traces sorted by timestamp"""
    traces = list(math_tutor_metrics["traces"].values())
    traces.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
    return traces[:limit]

