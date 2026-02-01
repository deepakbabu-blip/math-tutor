"""Node implementations for the Blog Review agent"""

from typing import Dict, Any
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI
import json
import os
from dotenv import load_dotenv

from .blog_review_state import BlogReviewState
from .blog_review_tools import extract_content_from_url, extract_content_from_pdf
from .config import setup_langsmith

# Ensure LangSmith is set up
setup_langsmith()

# Load environment variables
load_dotenv()

# Check for Groq configuration (priority - open-source models)
groq_api_key = os.getenv("GROQ_API_KEY")
groq_model = os.getenv("GROQ_MODEL", "gpt-oss-20B")  # Default: GPT OSS model on Groq

# Check for OpenAI configuration (fallback)
openai_api_key = os.getenv("OPENAI_API_KEY")
openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# Initialize LLM based on availability
llm = None

# Priority 1: Groq (open-source models)
use_groq = groq_api_key and groq_api_key != "your-groq-api-key-here" and "your-groq" not in groq_api_key.lower()

if use_groq:
    try:
        llm = ChatOpenAI(
            model=groq_model,
            api_key=groq_api_key,
            base_url="https://api.groq.com/openai/v1",
            temperature=0.7,
            max_tokens=2000
        )
        print(f"📝 Blog Review configured with Groq model: {groq_model}")
    except Exception as e:
        print(f"⚠️  Could not initialize Groq: {e}")
        print("📝 Falling back to OpenAI...")
        use_groq = False

# Priority 2: OpenAI (fallback)
if not llm:
    try:
        llm = ChatOpenAI(
            model=openai_model,
            api_key=openai_api_key,
            temperature=0.7,
            max_tokens=2000
        )
        print(f"📝 Blog Review configured with OpenAI model: {openai_model}")
    except Exception as e:
        print(f"⚠️  Could not initialize OpenAI: {e}")
        raise ValueError("No valid LLM provider configured. Please set GROQ_API_KEY or OPENAI_API_KEY in your .env file.")

# Bind tools to LLM
llm_with_tools = llm.bind_tools([extract_content_from_url, extract_content_from_pdf])

# System prompt for blog review
SYSTEM_PROMPT = """You are an expert blog and article reviewer. Your role is to provide comprehensive, constructive feedback on blog posts and articles.

When reviewing content, analyze:

1. **Content Quality**
   - Clarity and readability
   - Depth and comprehensiveness
   - Accuracy and fact-checking
   - Originality and unique perspective

2. **Structure & Organization**
   - Introduction effectiveness
   - Logical flow and transitions
   - Paragraph structure
   - Conclusion strength

3. **Engagement & Style**
   - Writing style and voice
   - Audience engagement
   - Use of examples and anecdotes
   - Call-to-action effectiveness

4. **Technical Aspects**
   - Grammar and spelling
   - Sentence variety
   - Word choice and vocabulary
   - Formatting and readability

Provide:
- A concise overall summary (2-3 sentences)
- 3-5 key strengths
- 3-5 areas for improvement
- 5-7 specific, actionable recommendations
- Scores (0-10) for: Clarity, Structure, Engagement, Grammar, Overall

Be constructive, specific, and encouraging. Focus on actionable improvements."""


def extract_content_node(state: BlogReviewState) -> BlogReviewState:
    """Extract content from URL or PDF"""
    print("📄 Extracting blog content...")
    
    blog_url = state.get("blog_url")
    blog_pdf = state.get("blog_pdf")
    blog_content = state.get("blog_content")
    
    # If content already extracted, skip
    if blog_content:
        print("📄 Content already extracted")
        return state
    
    # Extract from URL
    if blog_url:
        print(f"📄 Extracting from URL: {blog_url}")
        result = extract_content_from_url.invoke({"url": blog_url})
        
        if result.get("error"):
            state["error"] = f"Failed to extract content from URL: {result['error']}"
            return state
        
        state["blog_content"] = result.get("content", "")
        if not state["blog_content"]:
            state["error"] = "No content extracted from URL"
            return state
        
        print(f"📄 Extracted {len(state['blog_content'])} characters from URL")
        return state
    
    # Extract from PDF
    if blog_pdf:
        print(f"📄 Extracting from PDF: {blog_pdf}")
        result = extract_content_from_pdf.invoke({"pdf_path": blog_pdf})
        
        if result.get("error"):
            state["error"] = f"Failed to extract content from PDF: {result['error']}"
            return state
        
        state["blog_content"] = result.get("content", "")
        if not state["blog_content"]:
            state["error"] = "No content extracted from PDF"
            return state
        
        print(f"📄 Extracted {len(state['blog_content'])} characters from PDF")
        return state
    
    # No input provided
    state["error"] = "No blog URL or PDF provided"
    return state


def review_node(state: BlogReviewState) -> BlogReviewState:
    """Review the blog content and generate recommendations"""
    print("📝 Reviewing blog content...")
    
    blog_content = state.get("blog_content")
    if not blog_content:
        state["error"] = "No blog content to review"
        return state
    
    # Truncate content if too long (keep first 10000 chars for context)
    content_preview = blog_content[:10000] if len(blog_content) > 10000 else blog_content
    if len(blog_content) > 10000:
        content_preview += f"\n\n[Content truncated. Total length: {len(blog_content)} characters]"
    
    # Create prompt for review
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("human", """Please review the following blog/article content and provide a comprehensive analysis.

Blog Content:
{content}

Please provide your review in the following JSON format:
{{
    "summary": "Overall summary (2-3 sentences)",
    "strengths": ["strength 1", "strength 2", "strength 3"],
    "weaknesses": ["weakness 1", "weakness 2", "weakness 3"],
    "recommendations": ["recommendation 1", "recommendation 2", "recommendation 3"],
    "scores": {{
        "clarity": 8.5,
        "structure": 7.0,
        "engagement": 9.0,
        "grammar": 8.0,
        "overall": 8.1
    }}
}}""")
    ])
    
    try:
        # Get review from LLM
        chain = prompt | llm
        response = chain.invoke({"content": content_preview})
        
        # Extract content from response
        review_text = response.content if hasattr(response, 'content') else str(response)
        
        # Try to parse JSON from response
        try:
            # Look for JSON in the response
            json_start = review_text.find('{')
            json_end = review_text.rfind('}') + 1
            
            if json_start >= 0 and json_end > json_start:
                json_str = review_text[json_start:json_end]
                review_data = json.loads(json_str)
                
                state["review_summary"] = review_data.get("summary", "")
                state["strengths"] = review_data.get("strengths", [])
                state["weaknesses"] = review_data.get("weaknesses", [])
                state["recommendations"] = review_data.get("recommendations", [])
                state["score"] = review_data.get("scores", {})
            else:
                # If no JSON found, use the text as summary
                state["review_summary"] = review_text
                state["strengths"] = []
                state["weaknesses"] = []
                state["recommendations"] = []
                state["score"] = {}
        except json.JSONDecodeError:
            # If JSON parsing fails, use the text as summary
            state["review_summary"] = review_text
            state["strengths"] = []
            state["weaknesses"] = []
            state["recommendations"] = []
            state["score"] = {}
        
        print("📝 Review completed successfully")
        return state
        
    except Exception as e:
        state["error"] = f"Failed to generate review: {str(e)}"
        print(f"❌ Error in review_node: {e}")
        return state

