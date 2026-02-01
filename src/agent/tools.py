"""Tools for web search and topic discovery"""

import os
from typing import List, Dict, Any
from langchain_community.tools import DuckDuckGoSearchRun
from langchain_core.tools import tool


# Try to use Tavily if available, otherwise fallback to DuckDuckGo
try:
    from tavily import TavilyClient
    
    tavily_client = None
    if os.getenv("TAVILY_API_KEY"):
        tavily_client = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))
except ImportError:
    tavily_client = None

# Initialize DuckDuckGo search lazily to avoid import errors at startup
duckduckgo_search = None

def get_duckduckgo_search():
    """Get DuckDuckGo search instance, initializing if needed"""
    global duckduckgo_search
    if duckduckgo_search is None:
        try:
            duckduckgo_search = DuckDuckGoSearchRun()
        except Exception as e:
            print(f"Warning: DuckDuckGo search initialization failed: {e}")
            return None
    return duckduckgo_search


@tool
def search_trending_ai_topics() -> List[Dict[str, Any]]:
    """Search for currently trending AI topics on the web.
    
    Returns a list of trending AI topics with their relevance and context.
    """
    query = "trending AI artificial intelligence topics 2024 2025 latest news"
    
    # Try Tavily first for better results
    if tavily_client:
        try:
            response = tavily_client.search(
                query=query,
                search_depth="advanced",
                max_results=10
            )
            topics = []
            for result in response.get("results", []):
                topics.append({
                    "title": result.get("title", ""),
                    "content": result.get("content", ""),
                    "url": result.get("url", ""),
                    "score": result.get("score", 0.0)
                })
            return topics
        except Exception as e:
            print(f"Tavily search failed: {e}, falling back to DuckDuckGo")
    
    # Fallback to DuckDuckGo
    try:
        ddg = get_duckduckgo_search()
        if ddg is None:
            return []
        results = ddg.run(query)
        # Parse DuckDuckGo results (basic parsing)
        topics = [{
            "title": "Trending AI Topic",
            "content": str(results)[:500],
            "url": "",
            "score": 0.5
        }]
        return topics
    except Exception as e:
        print(f"DuckDuckGo search failed: {e}")
        return []


@tool
def research_topic(topic: str) -> Dict[str, Any]:
    """Research a specific AI topic in depth.
    
    Args:
        topic: The AI topic to research
        
    Returns:
        Dictionary with comprehensive information about the topic
    """
    query = f"{topic} AI artificial intelligence recent developments news 2024"
    
    # Try Tavily first
    if tavily_client:
        try:
            response = tavily_client.search(
                query=query,
                search_depth="advanced",
                max_results=5
            )
            research_data = {
                "topic": topic,
                "sources": [],
                "summary": "",
                "key_points": []
            }
            
            for result in response.get("results", []):
                research_data["sources"].append({
                    "title": result.get("title", ""),
                    "content": result.get("content", ""),
                    "url": result.get("url", "")
                })
            
            # Combine content for summary
            all_content = " ".join([r.get("content", "") for r in research_data["sources"]])
            research_data["summary"] = all_content[:2000]  # Limit summary length
            
            return research_data
        except Exception as e:
            print(f"Tavily research failed: {e}, falling back to DuckDuckGo")
    
    # Fallback to DuckDuckGo
    try:
        ddg = get_duckduckgo_search()
        if ddg is None:
            return {
                "topic": topic,
                "sources": [],
                "summary": "",
                "key_points": []
            }
        results = ddg.run(query)
        return {
            "topic": topic,
            "sources": [{"title": topic, "content": str(results)[:2000], "url": ""}],
            "summary": str(results)[:2000],
            "key_points": []
        }
    except Exception as e:
        print(f"DuckDuckGo research failed: {e}")
        return {
            "topic": topic,
            "sources": [],
            "summary": "",
            "key_points": []
        }

