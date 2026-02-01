"""Configuration and environment setup for the agent"""

import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# LangSmith configuration
def setup_langsmith():
    """Setup LangSmith tracing if API key is available"""
    langsmith_api_key = os.getenv("LANGSMITH_API_KEY")
    langsmith_project = os.getenv("LANGSMITH_PROJECT", "linkedin-blog-agent")
    
    if langsmith_api_key:
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGCHAIN_ENDPOINT"] = os.getenv(
            "LANGCHAIN_ENDPOINT",
            "https://api.smith.langchain.com"
        )
        os.environ["LANGCHAIN_PROJECT"] = langsmith_project
        print(f"✅ LangSmith tracing enabled (project: {langsmith_project})")
    else:
        print("ℹ️  LangSmith tracing disabled (no API key)")


def get_openai_config():
    """Get OpenAI configuration with support for custom endpoints"""
    return {
        "api_key": os.getenv("OPENAI_API_KEY"),
        "base_url": os.getenv("OPENAI_BASE_URL"),  # For proxies/custom endpoints
        "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    }

# Initialize LangSmith on import
setup_langsmith()


