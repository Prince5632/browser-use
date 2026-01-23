"""
Sikh Guru Content Monitor - Main Monitoring Agent

This module provides the core monitoring agent that:
- Searches Google Images for social media posts
- Filters for Facebook/Instagram content
- Analyzes content for hate/abuse
- Generates reports with evidence
"""

import asyncio
import os
import sys
import uuid
from datetime import datetime
from typing import Optional

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from dotenv import load_dotenv

load_dotenv()

from browser_use import Agent, Browser, ChatBrowserUse, ChatGoogle
from browser_use.llm import ChatOpenRouter

from content_analyzer import (
    ContentAnalyzer,
    ContentAnalysisResult,
    ContentCategory,
    detect_platform,
    is_social_media_url,
    is_news_article,
)
from report_generator import (
    Report,
    Finding,
    ReportGenerator,
    create_new_report,
)


# Time range options for Google search
TIME_RANGES = {
    "Past 24 hours": "qdr:d",
    "Past week": "qdr:w",
    "Past month": "qdr:m",
    "Past year": "qdr:y",
}


class SikhGuruContentMonitor:
    """
    Main monitoring agent for detecting hate content against Sikh Gurus.
    
    Uses browser-use agent to:
    1. Search Google Images with social media filters
    2. Navigate and analyze content
    3. Generate detailed reports
    """
    
    def __init__(
        self,
        llm_provider: str = "browser_use",
        model: str = "default",
        api_key: Optional[str] = None,
        headless: bool = False,
    ):
        self.llm = self._create_llm(llm_provider, model, api_key)
        self.headless = headless
        self.analyzer = ContentAnalyzer()
        self.report_generator = ReportGenerator()
        self.current_report: Optional[Report] = None
        self.is_running = False
        self.findings_callback = None  # Callback for live updates
        
    def _create_llm(self, provider: str, model: str, api_key: Optional[str]):
        """Create LLM instance based on provider."""
        if provider == "browser_use":
            return ChatBrowserUse()
        elif provider == "openrouter":
            from browser_use import ChatOpenAI
            return ChatOpenAI(
                model=model,
                base_url='https://openrouter.ai/api/v1',
                api_key=api_key or os.getenv('OPENROUTER_API_KEY'),
            )
        elif provider == "google":
            return ChatGoogle(
                model=model,
                api_key=api_key or os.getenv('GOOGLE_API_KEY'),
            )
        elif provider == "manus":
            from browser_use import ChatOpenAI
            # Manus AI uses OpenAI-compatible API
            return ChatOpenAI(
                model=model or "claude-sonnet-4-20250514",
                base_url='https://api.manus.ai/v1',
                api_key=api_key or os.getenv('MANUS_API_KEY'),
            )
        else:
            return ChatBrowserUse()
    
    def _build_search_query(self, time_range: str = "Past week") -> str:
        """Build the Google Images search query."""
        # Focus on social media platforms
        platform_filter = "site:facebook.com OR site:instagram.com"
        search_terms = "sikh guru"
        
        return f"{search_terms} {platform_filter}"
    
    def _build_search_task(self, time_range: str = "Past week", max_results: int = 20) -> str:
        """Build the task description for the browser-use agent."""
        
        return f"""You are an OSINT image-monitoring agent focused on detecting the visual content related to Sikhs, Punjabis, and Sikh Gurus on social media.
Your goal is to find a red turban sikh.

"""

    async def run_scan(
        self,
        time_range: str = "Past week",
        max_results: int = 20,
        on_finding: callable = None,
        on_status: callable = None,
    ) -> Report:
        """
        Run a content monitoring scan.
        
        Args:
            time_range: Time filter for search (Past 24 hours, Past week, etc.)
            max_results: Maximum number of results to analyze
            on_finding: Callback function called for each finding
            on_status: Callback function for status updates
            
        Returns:
            Report object with all findings
        """
        self.is_running = True
        self.findings_callback = on_finding
        
        # Create new report
        query = self._build_search_query(time_range)
        self.current_report = create_new_report(query, time_range)
        
        if on_status:
            on_status("Starting scan...")
        
        browser = None
        try:
            # Create browser with explicit headless setting
            # headless=False ensures the browser window opens visibly
            from browser_use import Browser
            browser = Browser(headless=self.headless)
            
            task = self._build_search_task(time_range, max_results)
            
            if on_status:
                on_status("Launching browser and searching Google Images...")
            
            agent = Agent(
                task=task,
                llm=self.llm,
                browser=browser,
            )
            
            # Run the agent - this will automatically start the browser
            result = await agent.run(max_steps=50)
            
            if on_status:
                on_status("Parsing results...")
            
            # Parse the agent's output for findings
            self._parse_agent_output(str(result), on_finding)
            
            # Finalize report
            self.current_report.finalize()
            
            if on_status:
                on_status(f"Scan complete. Found {self.current_report.summary.total_flagged} flagged items.")
            
        except Exception as e:
            if on_status:
                on_status(f"Error during scan: {str(e)}")
            raise
        finally:
            self.is_running = False
            # Clean up browser
            if browser:
                try:
                    await browser.stop()
                except:
                    pass
        
        return self.current_report
    
    def _parse_agent_output(self, output: str, on_finding: callable = None):
        """Parse the agent's output to extract findings."""
        import re
        
        # Debug: log raw output length
        print(f"[DEBUG] Raw output length: {len(output)} chars")
        
        # The agent result is an AgentHistoryList, convert to searchable text
        full_text = output
        
        # Try multiple parsing strategies
        findings_found = 0
        
        # Strategy 1: Look for ---FINDING--- blocks
        if "---FINDING---" in full_text:
            findings = full_text.split("---FINDING---")
            for finding_text in findings[1:]:
                if "---END---" in finding_text:
                    finding_text = finding_text.split("---END---")[0]
                try:
                    finding = self._parse_single_finding(finding_text)
                    if finding:
                        self.current_report.add_finding(finding)
                        findings_found += 1
                        if on_finding:
                            on_finding(finding)
                except Exception as e:
                    print(f"[DEBUG] Error parsing finding: {e}")
                    continue
        
        # Strategy 2: Look for URL patterns with context (fallback)
        if findings_found == 0:
            # Look for Facebook/Instagram URLs in the output
            url_pattern = r'(https?://(?:www\.)?(?:facebook\.com|instagram\.com|fb\.com)[^\s\)\]\"\'<>]+)'
            urls = re.findall(url_pattern, full_text)
            
            print(f"[DEBUG] Found {len(urls)} social media URLs in output")
            
            for url in set(urls):  # Deduplicate
                # Try to extract context around the URL
                url_idx = full_text.find(url)
                context_start = max(0, url_idx - 500)
                context_end = min(len(full_text), url_idx + 500)
                context = full_text[context_start:context_end]
                
                # Check if this context mentions hate/vulgar content
                hate_keywords = ['hate', 'vulgar', 'obscene', 'offensive', 'mockery', 
                                 'inappropriate', 'degrading', 'abusive', 'flag', 'problematic']
                
                context_lower = context.lower()
                if any(kw in context_lower for kw in hate_keywords):
                    # Create a finding from this context
                    platform = "facebook" if "facebook" in url.lower() or "fb.com" in url.lower() else "instagram"
                    
                    finding = Finding(
                        id=str(uuid.uuid4())[:8],
                        url=url,
                        platform=platform,
                        category="hate_speech",
                        confidence=0.6,  # Medium confidence for auto-detected
                        description=f"Auto-detected from agent browsing. Context suggests potential issue.",
                        text_content=context[:200] if context else "",
                        image_description="",
                    )
                    self.current_report.add_finding(finding)
                    findings_found += 1
                    if on_finding:
                        on_finding(finding)
        
        # Strategy 3: Look for extracted_content in results
        if "extracted_content=" in full_text or "extracted_content:" in full_text:
            # Parse ActionResult entries
            parts = re.split(r'ActionResult\(|ActionResult\s*\{', full_text)
            for part in parts[1:]:
                if 'extracted_content' in part:
                    # Try to get the extracted content
                    match = re.search(r"extracted_content[=:]\s*['\"](.+?)['\"]", part, re.DOTALL)
                    if match:
                        content = match.group(1)
                        if len(content) > 50 and ('http' in content or 'finding' in content.lower()):
                            print(f"[DEBUG] Found extracted_content: {content[:100]}...")
        
        print(f"[DEBUG] Total findings parsed: {findings_found}")
    
    def _parse_single_finding(self, text: str) -> Optional[Finding]:
        """Parse a single finding from agent output."""
        lines = text.strip().split('\n')
        data = {}
        
        for line in lines:
            if ':' in line:
                key, value = line.split(':', 1)
                data[key.strip().upper()] = value.strip()
        
        if not data.get('URL'):
            return None
        
        # Map category string to enum value
        category_map = {
            'HATE_SPEECH': 'hate_speech',
            'AI_GENERATED': 'ai_generated',
            'ABUSIVE_LANGUAGE': 'abusive_language',
            'INAPPROPRIATE_IMAGE': 'inappropriate_image',
        }
        category = category_map.get(data.get('CATEGORY', '').upper(), 'hate_speech')
        
        # Parse confidence
        confidence_str = data.get('CONFIDENCE', '50')
        try:
            confidence = float(confidence_str.replace('%', '')) / 100
        except:
            confidence = 0.5
        
        return Finding(
            id=str(uuid.uuid4())[:8],
            url=data.get('URL', ''),
            platform=data.get('PLATFORM', 'unknown').lower(),
            category=category,
            confidence=confidence,
            description=data.get('REASON', ''),
            text_content=data.get('TEXT', ''),
            image_description=data.get('IMAGE', ''),
        )
    
    def stop_scan(self):
        """Stop the current scan."""
        self.is_running = False
    
    def generate_report(self, format: str = "html") -> str:
        """Generate report in specified format."""
        if not self.current_report:
            return ""
        
        if format == "json":
            return self.report_generator.generate_json_report(self.current_report)
        else:
            return self.report_generator.generate_html_report(self.current_report)


async def run_monitor_demo():
    """Demo function to test the monitor."""
    monitor = SikhGuruContentMonitor(
        llm_provider="browser_use",
        headless=False,
    )
    
    def on_finding(finding):
        print(f"\n🚨 FINDING: {finding.category} - {finding.confidence*100:.0f}% confidence")
        print(f"   URL: {finding.url}")
        print(f"   Description: {finding.description}")
    
    def on_status(status):
        print(f"📊 Status: {status}")
    
    report = await monitor.run_scan(
        time_range="Past week",
        max_results=10,
        on_finding=on_finding,
        on_status=on_status,
    )
    
    # Generate report
    report_path = monitor.generate_report("html")
    print(f"\n📄 Report saved to: {report_path}")
    
    return report


if __name__ == "__main__":
    asyncio.run(run_monitor_demo())
