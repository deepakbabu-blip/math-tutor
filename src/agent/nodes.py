"""Node implementations for the LangGraph agent"""

import re
from typing import Dict, Any
from langchain_core.messages import HumanMessage, AIMessage
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from .state import AgentState
from .tools import search_trending_ai_topics, research_topic
from .config import setup_langsmith  # Ensure LangSmith is configured

# Ensure LangSmith is set up
setup_langsmith()

# Initialize LLM
llm = ChatOpenAI(
    model="gpt-4o",
    temperature=0.7,
    max_tokens=2000
)

reasoning_llm = ChatOpenAI(
    model="gpt-4o-mini",  # Using mini for cost efficiency, can switch to o3-mini when available
    temperature=0.3,
    max_tokens=1000
)


def topic_discovery_node(state: AgentState) -> AgentState:
    """Discover trending AI topics from the web"""
    print("🔍 Discovering trending AI topics...")
    
    # If topic is already provided, skip discovery
    if state.get("topic"):
        state["messages"].append(
            AIMessage(content=f"Using provided topic: {state['topic']}")
        )
        return state
    
    try:
        topics = search_trending_ai_topics.invoke({})
        
        state["trending_topics"] = topics
        state["messages"].append(
            AIMessage(content=f"Found {len(topics)} trending AI topics")
        )
        
        return state
    except Exception as e:
        state["error"] = f"Topic discovery failed: {str(e)}"
        return state


def topic_selection_node(state: AgentState) -> AgentState:
    """Select the most interesting topic from trending topics"""
    print("📌 Selecting most interesting topic...")
    
    if not state.get("trending_topics"):
        state["error"] = "No trending topics available"
        return state
    
    # Create prompt for topic selection
    topics_list = state["trending_topics"] or []
    if not topics_list:
        state["error"] = "No trending topics found"
        return state
    
    topics_text = "\n".join([
        f"- {t.get('title', 'Unknown') if isinstance(t, dict) else str(t)}: {(t.get('content', '') if isinstance(t, dict) else str(t))[:200]}"
        for t in topics_list[:5]
    ])
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are an expert at identifying thought-provoking and engaging AI topics 
        that would make excellent LinkedIn blog posts. Your goal is to select the topic that:
        1. Is currently trending and relevant
        2. Has depth for a meaningful discussion
        3. Would engage a professional audience
        4. Has interesting angles or controversies to explore
        
        Respond with ONLY the topic title or a brief description (max 50 words)."""),
        ("human", f"Here are trending AI topics:\n\n{topics_text}\n\nSelect the most interesting and thought-provoking topic for a LinkedIn blog post.")
    ])
    
    try:
        chain = prompt | reasoning_llm
        response = chain.invoke({})
        
        if not response or not hasattr(response, 'content'):
            # Fallback: use first topic title
            first_topic = topics_list[0] if topics_list else None
            if first_topic and isinstance(first_topic, dict):
                selected_topic = first_topic.get('title', 'AI Technology Trends')
            else:
                selected_topic = "AI Technology Trends"
            print(f"⚠️ Topic selection returned empty, using fallback: {selected_topic}")
        else:
            selected_topic = response.content.strip()
        
        if not selected_topic or selected_topic.lower() in ['none', 'null', '']:
            # Fallback to first topic
            first_topic = topics_list[0] if topics_list else None
            if first_topic and isinstance(first_topic, dict):
                selected_topic = first_topic.get('title', 'AI Technology Trends')
            else:
                selected_topic = "AI Technology Trends"
            print(f"⚠️ Topic selection invalid, using fallback: {selected_topic}")
        
        state["topic"] = selected_topic
        state["messages"].append(
            AIMessage(content=f"Selected topic: {selected_topic}")
        )
        print(f"✅ Selected topic: {selected_topic}")
        
        return state
    except Exception as e:
        error_msg = str(e)
        print(f"❌ Topic selection error: {error_msg}")
        # Fallback to first topic
        first_topic = topics_list[0] if topics_list else None
        if first_topic and isinstance(first_topic, dict):
            selected_topic = first_topic.get('title', 'AI Technology Trends')
        else:
            selected_topic = "AI Technology Trends"
        state["topic"] = selected_topic
        state["messages"].append(
            AIMessage(content=f"Selected topic (fallback): {selected_topic}")
        )
        print(f"⚠️ Using fallback topic: {selected_topic}")
        return state


def research_node(state: AgentState) -> AgentState:
    """Research the selected topic in depth"""
    topic = state.get("topic")
    print(f"🔬 Researching topic: {topic}...")
    
    if not topic or topic == "None" or str(topic).strip() == "":
        state["error"] = f"No valid topic selected for research (got: {topic})"
        return state
    
    try:
        research_data = research_topic.invoke({"topic": state["topic"]})
        state["topic_info"] = research_data
        state["messages"].append(
            AIMessage(content=f"Completed research on {state['topic']}")
        )
        
        return state
    except Exception as e:
        state["error"] = f"Research failed: {str(e)}"
        return state


def blog_generation_node(state: AgentState) -> AgentState:
    """Generate the LinkedIn blog post"""
    print("✍️ Generating blog post...")
    
    topic = state.get("topic")
    topic_info = state.get("topic_info") or {}
    
    print(f"   Topic: {topic}")
    print(f"   Topic info: {bool(topic_info)}")
    
    if not topic or str(topic).strip() == "" or topic == "None":
        state["error"] = f"No valid topic available for blog generation (got: {topic})"
        print(f"❌ {state['error']}")
        return state
    
    # Prepare research context - handle None topic_info
    if topic_info is None:
        topic_info = {}
    research_summary = topic_info.get("summary", "") if isinstance(topic_info, dict) else ""
    sources = topic_info.get("sources", []) if isinstance(topic_info, dict) else []
    sources_text = "\n".join([
        f"- {s.get('title', '') if isinstance(s, dict) else str(s)}: {(s.get('content', '') if isinstance(s, dict) else str(s))[:300]}"
        for s in sources[:3] if sources
    ]) if sources else ""
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are an expert LinkedIn content creator specializing in AI and technology.
        Write an engaging, thought-provoking blog post that:
        1. Is under 1000 words (strict limit)
        2. Provides unique insights and perspectives
        3. Is professional yet accessible
        4. Includes concrete examples and real-world implications
        5. Ends with a thought-provoking question or call to action
        6. Uses clear structure with paragraphs and engaging language
        
        Write ONLY the blog content, no meta-commentary."""),
        ("human", f"""Write a LinkedIn blog post about: {topic}

Research context:
{research_summary}

Key sources:
{sources_text}

Make it engaging, insightful, and under 1000 words.""")
    ])
    
    try:
        chain = prompt | llm
        response = chain.invoke({})
        
        if not response or not hasattr(response, 'content'):
            state["error"] = "Blog generation returned empty response. Check OpenAI API key."
            return state
        
        blog_content = response.content.strip() if response.content else ""
        
        if not blog_content:
            state["error"] = "Blog generation produced empty content. Check OpenAI API key and model access."
            return state
        
        # Validate word count
        word_count = len(blog_content.split())
        if word_count > 1000:
            # Truncate if needed
            words = blog_content.split()[:1000]
            blog_content = " ".join(words) + "..."
            word_count = 1000
        
        state["blog_content"] = blog_content
        word_counts = state.get("word_counts") or {}
        word_counts["blog"] = word_count
        state["word_counts"] = word_counts
        state["messages"].append(
            AIMessage(content=f"Generated blog post ({word_count} words)")
        )
        
        return state
    except Exception as e:
        error_msg = str(e)
        if "api key" in error_msg.lower() or "authentication" in error_msg.lower():
            state["error"] = f"OpenAI API authentication failed. Please check your OPENAI_API_KEY in .env file. Error: {error_msg}"
        else:
            state["error"] = f"Blog generation failed: {error_msg}"
        print(f"❌ Blog generation error: {error_msg}")
        return state


def summary_generation_node(state: AgentState) -> AgentState:
    """Generate LinkedIn summary post with hashtags"""
    print("📝 Generating summary post...")
    
    blog_content = state.get("blog_content")
    topic = state.get("topic")
    
    if not blog_content:
        state["error"] = "No blog content available for summary"
        return state
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are an expert at creating engaging LinkedIn summary posts.
        Create a compelling summary that:
        1. Is under 100 words (strict limit)
        2. Captures the key insight or hook from the blog
        3. Is engaging and encourages clicks/engagement
        4. Includes 5-10 relevant hashtags at the end
        5. Uses a professional but conversational tone
        
        Format: Summary text followed by hashtags on the same line or new line.
        Example: "Exciting insights on AI... #AI #MachineLearning #Tech"
        
        Write ONLY the summary with hashtags, no meta-commentary."""),
        ("human", f"""Blog topic: {topic}

Blog content:
{blog_content[:1500]}

Create an engaging LinkedIn summary post (under 100 words) with relevant hashtags.""")
    ])
    
    try:
        chain = prompt | llm
        response = chain.invoke({})
        
        if not response or not hasattr(response, 'content'):
            state["error"] = "Summary generation returned empty response. Check OpenAI API key."
            return state
        
        summary_post = response.content.strip() if response.content else ""
        
        if not summary_post:
            state["error"] = "Summary generation produced empty content. Check OpenAI API key and model access."
            return state
        
        # Extract hashtags
        hashtags = re.findall(r'#\w+', summary_post)
        
        # Validate word count (excluding hashtags)
        text_without_hashtags = re.sub(r'#\w+', '', summary_post)
        word_count = len(text_without_hashtags.split())
        
        if word_count > 100:
            # Truncate if needed
            words = text_without_hashtags.split()[:100]
            summary_post = " ".join(words) + " " + " ".join(hashtags)
            word_count = 100
        
        state["summary_post"] = summary_post
        state["hashtags"] = hashtags
        word_counts = state.get("word_counts") or {}
        word_counts["summary"] = word_count
        state["word_counts"] = word_counts
        state["messages"].append(
            AIMessage(content=f"Generated summary post ({word_count} words, {len(hashtags)} hashtags)")
        )
        
        return state
    except Exception as e:
        error_msg = str(e)
        if "api key" in error_msg.lower() or "authentication" in error_msg.lower():
            state["error"] = f"OpenAI API authentication failed. Please check your OPENAI_API_KEY in .env file. Error: {error_msg}"
        else:
            state["error"] = f"Summary generation failed: {error_msg}"
        print(f"❌ Summary generation error: {error_msg}")
        return state


def validation_node(state: AgentState) -> AgentState:
    """Validate the generated content"""
    print("✅ Validating content...")
    
    errors = []
    
    # Check blog word count - handle None word_counts
    word_counts = state.get("word_counts") or {}
    blog_word_count = word_counts.get("blog", 0) if isinstance(word_counts, dict) else 0
    if blog_word_count > 1000:
        errors.append(f"Blog exceeds 1000 words: {blog_word_count}")
    
    # Check summary word count
    summary_word_count = word_counts.get("summary", 0) if isinstance(word_counts, dict) else 0
    if summary_word_count > 100:
        errors.append(f"Summary exceeds 100 words: {summary_word_count}")
    
    # Check if content exists
    if not state.get("blog_content"):
        errors.append("Blog content is missing")
    
    if not state.get("summary_post"):
        errors.append("Summary post is missing")
    
    if not state.get("hashtags"):
        errors.append("No hashtags found")
    
    if errors:
        state["error"] = "; ".join(errors)
    else:
        state["messages"].append(
            AIMessage(content="✅ All validations passed!")
        )
    
    return state

