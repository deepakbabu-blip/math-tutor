"""Web research service for gathering information about intents"""

import os
from typing import Dict, Any, List
from langchain_community.tools import DuckDuckGoSearchRun

# Try to use Tavily if available
try:
    from tavily import TavilyClient
    
    tavily_client = None
    if os.getenv("TAVILY_API_KEY"):
        tavily_client = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))
except ImportError:
    tavily_client = None

# Initialize DuckDuckGo search lazily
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


def research_intent(intent: str, max_results: int = 10) -> Dict[str, Any]:
    """
    Research information about a given intent/topic from the web.
    
    Args:
        intent: The topic/intent to research
        max_results: Maximum number of results to return
        
    Returns:
        Dictionary containing research results with summary, sources, and key points
    """
    query = f"{intent} latest news updates recent developments"
    
    research_data = {
        "intent": intent,
        "summary": "",
        "sources": [],
        "key_points": [],
        "timestamp": None
    }
    
    # Try Tavily first for better results
    if tavily_client:
        try:
            response = tavily_client.search(
                query=query,
                search_depth="advanced",
                max_results=max_results
            )
            
            sources = []
            all_content = []
            
            for result in response.get("results", []):
                source = {
                    "title": result.get("title", ""),
                    "content": result.get("content", ""),
                    "url": result.get("url", ""),
                    "score": result.get("score", 0.0)
                }
                sources.append(source)
                all_content.append(result.get("content", ""))
            
            # Create summary from all content
            combined_content = " ".join(all_content)
            research_data["summary"] = combined_content[:3000]  # Limit summary length
            research_data["sources"] = sources
            
            # Extract key points (first few sentences from top sources)
            key_points = []
            for source in sources[:5]:
                content = source.get("content", "")
                if content:
                    # Take first sentence as key point
                    first_sentence = content.split('.')[0] + '.' if '.' in content else content[:200]
                    key_points.append(first_sentence[:200])
            
            research_data["key_points"] = key_points[:5]
            
            return research_data
            
        except Exception as e:
            print(f"Tavily search failed: {e}, falling back to DuckDuckGo")
    
    # Fallback to DuckDuckGo
    try:
        ddg = get_duckduckgo_search()
        if ddg is None:
            return {
                "intent": intent,
                "summary": f"Unable to research '{intent}' at this time. Please try again later.",
                "sources": [],
                "key_points": [],
                "timestamp": None
            }
        
        results = ddg.run(query)
        results_str = str(results)
        
        research_data["summary"] = results_str[:3000]
        research_data["sources"] = [{
            "title": f"Search results for {intent}",
            "content": results_str,
            "url": "",
            "score": 0.5
        }]
        
        # Extract key points
        sentences = results_str.split('.')[:5]
        research_data["key_points"] = [s.strip() + '.' for s in sentences if s.strip()][:5]
        
        return research_data
        
    except Exception as e:
        print(f"DuckDuckGo research failed: {e}")
        return {
            "intent": intent,
            "summary": f"Error researching '{intent}': {str(e)}",
            "sources": [],
            "key_points": [],
            "timestamp": None
        }


def format_email_summary(research_data: Dict[str, Any]) -> str:
    """
    Format research data into an email-friendly summary.
    
    Args:
        research_data: Research data from research_intent()
        
    Returns:
        Formatted HTML email content
    """
    intent = research_data.get("intent", "Unknown")
    summary = research_data.get("summary", "No information available.")
    key_points = research_data.get("key_points", [])
    sources = research_data.get("sources", [])
    
    # Build key points HTML
    key_points_html = ""
    if key_points:
        key_points_list = "".join([f"<li>{point}</li>" for point in key_points])
        key_points_html = f"""
                <div class="key-points">
                    <h3>Key Points</h3>
                    <ul>
                        {key_points_list}
                    </ul>
                </div>
                """
    
    # Build sources HTML
    sources_html = ""
    if sources:
        source_items = []
        for source in sources[:5]:
            title = source.get('title', 'Untitled')
            content = source.get('content', '')[:200]
            url = source.get('url', '')
            read_more = f'<br><a href="{url}" target="_blank">Read more</a>' if url else ''
            source_items.append(f"""
                        <div class="source-item">
                            <strong>{title}</strong><br>
                            {content}...
                            {read_more}
                        </div>
                        """)
        sources_list = "".join(source_items)
        sources_html = f"""
                <div class="sources">
                    <h3>Sources</h3>
                    {sources_list}
                </div>
                """
    
    # Build summary text
    summary_text = summary[:1000] + ('...' if len(summary) > 1000 else '')
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background-color: #4CAF50; color: white; padding: 20px; border-radius: 5px 5px 0 0; }}
            .content {{ background-color: #f9f9f9; padding: 20px; border: 1px solid #ddd; }}
            .key-points {{ background-color: #e8f5e9; padding: 15px; margin: 15px 0; border-left: 4px solid #4CAF50; }}
            .key-points ul {{ margin: 10px 0; padding-left: 20px; }}
            .sources {{ margin-top: 20px; padding-top: 15px; border-top: 1px solid #ddd; }}
            .source-item {{ margin: 10px 0; padding: 10px; background-color: white; border-radius: 3px; }}
            .source-item a {{ color: #4CAF50; text-decoration: none; }}
            .footer {{ text-align: center; padding: 20px; color: #666; font-size: 12px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>📰 Update on: {intent}</h1>
            </div>
            <div class="content">
                <h2>Summary</h2>
                <p>{summary_text}</p>
                
                {key_points_html}
                
                {sources_html}
            </div>
            <div class="footer">
                <p>This is an automated update. You can manage your subscriptions at the subscription portal.</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    return html_content

