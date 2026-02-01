"""Node implementations for the Reviewer Agent"""

from typing import Dict, Any
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI
import json
import os
from dotenv import load_dotenv

from .reviewer_agent_state import ReviewerAgentState
from .reviewer_agent_tools import extract_content_from_url, extract_content_from_pdf
from .config import setup_langsmith

# Ensure LangSmith is set up
setup_langsmith()

# Load environment variables
load_dotenv()

# Check for Groq configuration (required)
groq_api_key = os.getenv("GROQ_API_KEY")
groq_model = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")  # Default: Llama 3.1 8B Instant on Groq

# Initialize LLM with Groq only
llm = None

# Check if Groq API key is provided
if not groq_api_key or groq_api_key == "your-groq-api-key-here" or "your-groq" in groq_api_key.lower():
    raise ValueError(
        "GROQ_API_KEY is required but not configured. "
        "Please set GROQ_API_KEY in your .env file. "
        "You can get your API key from https://console.groq.com/keys"
    )

# Initialize Groq LLM
try:
    llm = ChatOpenAI(
        model=groq_model,
        api_key=groq_api_key,
        base_url="https://api.groq.com/openai/v1",
        temperature=0.7,
        max_tokens=3000
    )
    print(f"📝 Reviewer Agent configured with Groq model: {groq_model}")
except Exception as e:
    raise ValueError(f"Failed to initialize Groq LLM: {str(e)}. Please check your GROQ_API_KEY and GROQ_MODEL settings.")

# Bind tools to LLM
llm_with_tools = llm.bind_tools([extract_content_from_url, extract_content_from_pdf])

# System prompt for article review
SYSTEM_PROMPT = """You are an expert article reviewer and writing coach. Your role is to provide comprehensive, constructive feedback on text articles to help improve their quality.

When reviewing an article, analyze:

1. **Content Quality**
   - Clarity and readability
   - Depth and comprehensiveness
   - Accuracy and fact-checking
   - Originality and unique perspective
   - Relevance and value to the reader

2. **Structure & Organization**
   - Introduction effectiveness and hook
   - Logical flow and transitions between paragraphs
   - Paragraph structure and coherence
   - Conclusion strength and call-to-action
   - Overall organization and hierarchy

3. **Writing Style & Engagement**
   - Writing style and voice consistency
   - Audience engagement and readability
   - Use of examples, anecdotes, and evidence
   - Tone appropriateness
   - Sentence variety and rhythm

4. **Technical Aspects**
   - Grammar and spelling accuracy
   - Punctuation and formatting
   - Word choice and vocabulary
   - Sentence structure and clarity
   - Consistency in style and formatting

Provide comprehensive feedback including:
- A concise overall summary (2-3 sentences)
- 3-5 key strengths
- 3-5 areas for improvement
- 5-7 specific, actionable recommendations
- Detailed grammar and spelling issues (if any)
- Style suggestions for improvement
- Structure and organization feedback
- Content enhancement suggestions
- Scores (0-10) for: Clarity, Structure, Engagement, Grammar, Overall Quality

Be constructive, specific, and encouraging. Focus on actionable improvements that will help the writer enhance their article."""


def extract_content_node(state: ReviewerAgentState) -> ReviewerAgentState:
    """Extract content from text input, URL, or PDF"""
    print("📄 Extracting article content...")
    
    article_text = state.get("article_text")
    article_url = state.get("article_url")
    article_pdf = state.get("article_pdf")
    content = state.get("content")
    
    # If content already extracted, skip
    if content:
        print("📄 Content already extracted")
        return state
    
    # Priority 1: Direct text input
    if article_text:
        print(f"📄 Using provided text ({len(article_text)} characters)")
        state["content"] = article_text.strip()
        return state
    
    # Priority 2: Extract from URL
    if article_url:
        print(f"📄 Extracting from URL: {article_url}")
        result = extract_content_from_url.invoke({"url": article_url})
        
        if result.get("error"):
            state["error"] = f"Failed to extract content from URL: {result['error']}"
            return state
        
        extracted_content = result.get("content", "")
        if not extracted_content:
            state["error"] = "No content extracted from URL"
            return state
        
        state["content"] = extracted_content
        print(f"📄 Extracted {len(state['content'])} characters from URL")
        return state
    
    # Priority 3: Extract from PDF
    if article_pdf:
        print(f"📄 Extracting from PDF: {article_pdf}")
        result = extract_content_from_pdf.invoke({"pdf_path": article_pdf})
        
        if result.get("error"):
            state["error"] = f"Failed to extract content from PDF: {result['error']}"
            return state
        
        extracted_content = result.get("content", "")
        if not extracted_content:
            state["error"] = "No content extracted from PDF"
            return state
        
        state["content"] = extracted_content
        print(f"📄 Extracted {len(state['content'])} characters from PDF")
        return state
    
    # No input provided
    state["error"] = "No article text, URL, or PDF provided"
    return state


def review_node(state: ReviewerAgentState) -> ReviewerAgentState:
    """Review the article content and generate comprehensive feedback"""
    print("📝 Reviewing article content...")
    
    content = state.get("content")
    if not content:
        state["error"] = "No article content to review"
        return state
    
    # Truncate content if too long (keep first 15000 chars for context)
    content_preview = content[:15000] if len(content) > 15000 else content
    if len(content) > 15000:
        content_preview += f"\n\n[Content truncated. Total length: {len(content)} characters]"
    
    # Create prompt for comprehensive review
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("human", """Please review the following article and provide comprehensive feedback for improvement.

Article Content:
{content}

Please provide your review in the following JSON format:
{{
    "summary": "Overall summary (2-3 sentences)",
    "strengths": ["strength 1", "strength 2", "strength 3", "strength 4", "strength 5"],
    "weaknesses": ["weakness 1", "weakness 2", "weakness 3", "weakness 4", "weakness 5"],
    "improvements": ["improvement suggestion 1", "improvement suggestion 2", "improvement suggestion 3", "improvement suggestion 4", "improvement suggestion 5", "improvement suggestion 6", "improvement suggestion 7"],
    "grammar_issues": ["grammar issue 1", "grammar issue 2", ...],
    "style_suggestions": ["style suggestion 1", "style suggestion 2", ...],
    "structure_feedback": "Detailed feedback on structure and organization",
    "content_suggestions": ["content suggestion 1", "content suggestion 2", ...],
    "scores": {{
        "clarity": 8.5,
        "structure": 7.0,
        "engagement": 9.0,
        "grammar": 8.0,
        "overall": 8.1
    }}
}}

Be thorough and specific in your feedback.""")
    ])
    
    try:
        # Get review from LLM (Groq only)
        chain = prompt | llm
        response = chain.invoke({"content": content_preview})
        
        # Extract content from response
        review_text = response.content if hasattr(response, 'content') else str(response)
        
    except Exception as api_error:
        # Handle Groq API errors
        error_str = str(api_error).lower()
        if "model" in error_str or "not found" in error_str or "404" in error_str or "decommissioned" in error_str:
            state["error"] = f"Groq model error: {str(api_error)}. Please check your GROQ_MODEL setting. Try: llama-3.1-8b-instant, mixtral-8x7b-32768, llama3-8b-8192, or gemma-7b-it"
        elif "api key" in error_str or "401" in error_str or "unauthorized" in error_str:
            state["error"] = f"Groq API key error: {str(api_error)}. Please check your GROQ_API_KEY in your .env file."
        else:
            state["error"] = f"Failed to generate review with Groq: {str(api_error)}"
        print(f"❌ Error in review_node: {api_error}")
        return state
    
    # Try to parse JSON from response
    try:
        try:
            # Look for JSON in the response
            json_start = review_text.find('{')
            json_end = review_text.rfind('}') + 1
            
            if json_start >= 0 and json_end > json_start:
                json_str = review_text[json_start:json_end]
                review_data = json.loads(json_str)
                
                # Populate state with review data
                state["review_summary"] = review_data.get("summary", "")
                state["strengths"] = review_data.get("strengths", [])
                state["weaknesses"] = review_data.get("weaknesses", [])
                state["improvements"] = review_data.get("improvements", [])
                
                # Ensure scores is a dictionary with numeric values
                scores_raw = review_data.get("scores", {})
                if isinstance(scores_raw, dict):
                    # Convert all values to float if they're not already
                    scores_clean = {}
                    for key, value in scores_raw.items():
                        try:
                            scores_clean[key] = float(value) if value is not None else 0.0
                        except (ValueError, TypeError):
                            scores_clean[key] = 0.0
                    state["scores"] = scores_clean
                    print(f"📊 Scores extracted: {scores_clean}")
                else:
                    state["scores"] = {}
                    print(f"⚠️  Scores not in expected format: {type(scores_raw)}")
                
                state["grammar_issues"] = review_data.get("grammar_issues", [])
                state["style_suggestions"] = review_data.get("style_suggestions", [])
                state["structure_feedback"] = review_data.get("structure_feedback", "")
                state["content_suggestions"] = review_data.get("content_suggestions", [])
            else:
                # If no JSON found, use the text as summary
                state["review_summary"] = review_text
                state["strengths"] = []
                state["weaknesses"] = []
                state["improvements"] = []
                state["scores"] = {}
                state["grammar_issues"] = []
                state["style_suggestions"] = []
                state["structure_feedback"] = ""
                state["content_suggestions"] = []
        except json.JSONDecodeError as e:
            # If JSON parsing fails, use the text as summary
            print(f"⚠️  Could not parse JSON response: {e}")
            state["review_summary"] = review_text
            state["strengths"] = []
            state["weaknesses"] = []
            state["improvements"] = []
            state["scores"] = {}
            state["grammar_issues"] = []
            state["style_suggestions"] = []
            state["structure_feedback"] = ""
            state["content_suggestions"] = []
        
        print("📝 Review completed successfully")
        return state
        
    except Exception as e:
        state["error"] = f"Failed to generate review: {str(e)}"
        print(f"❌ Error in review_node: {e}")
        return state

