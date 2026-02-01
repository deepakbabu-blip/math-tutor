"""Tools for the Blog Review agent"""

import os
import re
from typing import Dict, Any, Optional
from langchain_core.tools import tool
import requests
from urllib.parse import urlparse

# Try to import BeautifulSoup, but handle gracefully if not available
try:
    from bs4 import BeautifulSoup
    HAS_BS4 = True
except ImportError:
    HAS_BS4 = False
    BeautifulSoup = None


@tool
def extract_content_from_url(url: str) -> Dict[str, Any]:
    """Extracts text content from a web URL.
    
    Args:
        url: The URL of the blog/article to extract content from
        
    Returns:
        Dictionary with 'content' (string) and 'title' (string)
    """
    if not HAS_BS4:
        return {
            "content": "",
            "title": "",
            "error": "BeautifulSoup4 (bs4) is not installed. Please install it with: pip install beautifulsoup4"
        }
    
    try:
        # Validate URL
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            return {
                "content": "",
                "title": "",
                "error": "Invalid URL format"
            }
        
        # Fetch the webpage
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        # Parse HTML
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Remove script and style elements
        for script in soup(["script", "style", "nav", "footer", "header", "aside"]):
            script.decompose()
        
        # Try to find main content
        # Common article/content selectors
        content_selectors = [
            'article',
            '[role="main"]',
            '.post-content',
            '.article-content',
            '.entry-content',
            '.content',
            'main',
            '.post-body',
            '.article-body'
        ]
        
        content_text = ""
        title = ""
        
        # Try to find title
        title_tag = soup.find('title')
        if title_tag:
            title = title_tag.get_text().strip()
        
        # Try to find h1
        h1_tag = soup.find('h1')
        if h1_tag:
            title = h1_tag.get_text().strip() or title
        
        # Try content selectors
        for selector in content_selectors:
            content_elem = soup.select_one(selector)
            if content_elem:
                content_text = content_elem.get_text(separator='\n', strip=True)
                if len(content_text) > 500:  # Found substantial content
                    break
        
        # Fallback: get all text from body
        if not content_text or len(content_text) < 500:
            body = soup.find('body')
            if body:
                content_text = body.get_text(separator='\n', strip=True)
        
        # Clean up the text
        content_text = re.sub(r'\n\s*\n', '\n\n', content_text)  # Remove excessive newlines
        content_text = content_text.strip()
        
        if not content_text:
            return {
                "content": "",
                "title": title or "Untitled",
                "error": "Could not extract content from URL"
            }
        
        return {
            "content": content_text,
            "title": title or "Untitled",
            "error": None
        }
        
    except requests.exceptions.RequestException as e:
        return {
            "content": "",
            "title": "",
            "error": f"Failed to fetch URL: {str(e)}"
        }
    except Exception as e:
        return {
            "content": "",
            "title": "",
            "error": f"Error extracting content: {str(e)}"
        }


@tool
def extract_content_from_pdf(pdf_path: str) -> Dict[str, Any]:
    """Extracts text content from a PDF file.
    
    Args:
        pdf_path: Path to the PDF file
        
    Returns:
        Dictionary with 'content' (string) and 'title' (string)
    """
    try:
        # Try pypdf first (newer library)
        try:
            from pypdf import PdfReader
        except ImportError:
            # Fallback to PyPDF2
            try:
                from PyPDF2 import PdfReader
            except ImportError:
                return {
                    "content": "",
                    "title": "",
                    "error": "PDF library not installed. Please install pypdf or PyPDF2"
                }
        
        # Check if file exists
        if not os.path.exists(pdf_path):
            return {
                "content": "",
                "title": "",
                "error": f"PDF file not found: {pdf_path}"
            }
        
        # Read PDF
        reader = PdfReader(pdf_path)
        
        # Extract title from metadata
        title = ""
        if reader.metadata:
            title = reader.metadata.get('/Title', '') or reader.metadata.get('Title', '')
        
        # Extract text from all pages
        content_parts = []
        for page_num, page in enumerate(reader.pages):
            try:
                text = page.extract_text()
                if text:
                    content_parts.append(text)
            except Exception as e:
                print(f"Warning: Could not extract text from page {page_num + 1}: {e}")
        
        content_text = '\n\n'.join(content_parts).strip()
        
        if not content_text:
            return {
                "content": "",
                "title": title or "Untitled PDF",
                "error": "Could not extract text from PDF"
            }
        
        return {
            "content": content_text,
            "title": title or "Untitled PDF",
            "error": None
        }
        
    except Exception as e:
        return {
            "content": "",
            "title": "",
            "error": f"Error reading PDF: {str(e)}"
        }

