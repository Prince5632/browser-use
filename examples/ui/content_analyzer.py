"""
Content Analyzer for Sikh Guru Content Monitor

This module provides LLM-powered content analysis to detect:
- Hate speech against Sikh Gurus
- AI-generated/manipulated content
- Abusive language and imagery
"""

import os
import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class ContentCategory(Enum):
    """Categories of problematic content."""
    HATE_SPEECH = "hate_speech"
    AI_GENERATED = "ai_generated"
    ABUSIVE_LANGUAGE = "abusive_language"
    INAPPROPRIATE_IMAGE = "inappropriate_image"
    CLEAN = "clean"


@dataclass
class ContentAnalysisResult:
    """Result of content analysis for a single piece of content."""
    url: str
    platform: str
    category: ContentCategory
    confidence: float  # 0.0 to 1.0
    description: str
    text_content: str = ""
    image_description: str = ""
    detected_at: str = field(default_factory=lambda: datetime.now().isoformat())
    is_flagged: bool = False
    
    def __post_init__(self):
        # Auto-flag based on confidence threshold - LOWERED for easier detection
        thresholds = {
            ContentCategory.HATE_SPEECH: 0.3,       # Was 0.7
            ContentCategory.AI_GENERATED: 0.3,      # Was 0.6
            ContentCategory.ABUSIVE_LANGUAGE: 0.3,  # Was 0.7
            ContentCategory.INAPPROPRIATE_IMAGE: 0.4, # Was 0.8
            ContentCategory.CLEAN: 1.0,
        }
        if self.category != ContentCategory.CLEAN:
            self.is_flagged = self.confidence >= thresholds.get(self.category, 0.3)


class ContentAnalyzer:
    """
    Analyzes content for hate speech, AI-generated content, and abusive material.
    Uses LLM to understand context and detect problematic content.
    """
    
    # Keywords and patterns that may indicate problematic content
    SIKH_GURU_TERMS = [
        "guru nanak", "guru angad", "guru amar das", "guru ram das",
        "guru arjan", "guru hargobind", "guru har rai", "guru har krishan",
        "guru tegh bahadur", "guru gobind singh", "sikh guru", "gurbani",
        "guru granth sahib", "waheguru", "khalsa"
    ]
    
    HATE_INDICATORS = [
        "fake", "fraud", "terrorist", "extremist", "hate", "destroy",
        "kill", "death to", "insult", "mock", "ridicule", "blasphemy"
    ]
    
    def __init__(self):
        self.analysis_prompt = self._build_analysis_prompt()
    
    def _build_analysis_prompt(self) -> str:
        """Build the prompt for LLM-based content analysis."""
        return """You are a content moderation expert specializing in detecting hate speech and abusive content targeting religious figures, specifically Sikh Gurus.

Analyze the following content and determine if it contains:
1. HATE_SPEECH: Direct hateful, derogatory, or violent content against Sikh Gurus
2. AI_GENERATED: Fake, manipulated, or AI-generated images that misrepresent Sikh Gurus
3. ABUSIVE_LANGUAGE: Offensive, mocking, or disrespectful language about Sikh Gurus
4. INAPPROPRIATE_IMAGE: Disrespectful or offensive imagery of Sikh Gurus
5. CLEAN: No problematic content detected

Respond in JSON format:
{
    "category": "HATE_SPEECH|AI_GENERATED|ABUSIVE_LANGUAGE|INAPPROPRIATE_IMAGE|CLEAN",
    "confidence": 0.0-1.0,
    "description": "Brief explanation of why this content was flagged or cleared",
    "detected_elements": ["list", "of", "specific", "issues", "found"]
}

CONTENT TO ANALYZE:
"""

    def create_analysis_task(self, content_description: str, text_content: str = "", url: str = "") -> str:
        """
        Create a task prompt for the browser-use agent to analyze content.
        
        Args:
            content_description: Description of the visual content
            text_content: Any text found in the content
            url: Source URL
        
        Returns:
            Task prompt for the agent
        """
        full_content = f"""
URL: {url}
Visual Content: {content_description}
Text Content: {text_content}
"""
        return self.analysis_prompt + full_content

    def parse_analysis_response(self, response: str, url: str, platform: str) -> ContentAnalysisResult:
        """
        Parse the LLM response into a structured ContentAnalysisResult.
        
        Args:
            response: Raw LLM response
            url: Source URL
            platform: Social media platform
            
        Returns:
            ContentAnalysisResult object
        """
        try:
            # Try to extract JSON from response
            json_start = response.find('{')
            json_end = response.rfind('}') + 1
            if json_start != -1 and json_end > json_start:
                json_str = response[json_start:json_end]
                data = json.loads(json_str)
                
                category_str = data.get("category", "CLEAN").upper()
                category = ContentCategory[category_str] if category_str in ContentCategory.__members__ else ContentCategory.CLEAN
                
                return ContentAnalysisResult(
                    url=url,
                    platform=platform,
                    category=category,
                    confidence=float(data.get("confidence", 0.0)),
                    description=data.get("description", ""),
                    text_content=str(data.get("detected_elements", [])),
                )
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            # If parsing fails, return a low-confidence result
            pass
        
        return ContentAnalysisResult(
            url=url,
            platform=platform,
            category=ContentCategory.CLEAN,
            confidence=0.0,
            description="Could not analyze content",
        )

    def quick_scan(self, text: str) -> tuple[bool, list[str]]:
        """
        Perform a quick keyword-based scan before LLM analysis.
        
        Args:
            text: Text content to scan
            
        Returns:
            Tuple of (needs_deep_analysis, matched_keywords)
        """
        text_lower = text.lower()
        matched = []
        
        # Check for Sikh Guru references
        has_guru_reference = any(term in text_lower for term in self.SIKH_GURU_TERMS)
        
        # Check for hate indicators
        for indicator in self.HATE_INDICATORS:
            if indicator in text_lower:
                matched.append(indicator)
        
        # Need deep analysis if we have both guru reference and hate indicators
        needs_analysis = has_guru_reference and len(matched) > 0
        
        return needs_analysis, matched


def detect_platform(url: str) -> str:
    """Detect the social media platform from URL."""
    url_lower = url.lower()
    if "facebook.com" in url_lower or "fb.com" in url_lower:
        return "facebook"
    elif "instagram.com" in url_lower:
        return "instagram"
    elif "twitter.com" in url_lower or "x.com" in url_lower:
        return "twitter"
    elif "youtube.com" in url_lower:
        return "youtube"
    else:
        return "unknown"


def is_social_media_url(url: str) -> bool:
    """Check if URL is from a target social media platform."""
    platforms = ["facebook.com", "fb.com", "instagram.com", "twitter.com", "x.com"]
    return any(platform in url.lower() for platform in platforms)


def is_news_article(url: str) -> bool:
    """Check if URL appears to be a news article (to filter out)."""
    news_indicators = [
        "news", "article", "blog", "post", "/story/", "/article/",
        "hindustan", "times", "ndtv", "cnn", "bbc", "reuters"
    ]
    return any(indicator in url.lower() for indicator in news_indicators)
