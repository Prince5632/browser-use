"""
Sikh Guru Content Monitor - Dashboard UI

Gradio-based dashboard for:
- Running content scans
- Viewing live findings
- Generating and downloading reports
"""

import asyncio
import os
import sys
from pathlib import Path

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from dotenv import load_dotenv

load_dotenv()

import gradio as gr

from sikh_guru_monitor import SikhGuruContentMonitor, TIME_RANGES
from report_generator import Finding


# Global state
current_monitor = None
findings_list = []
scan_status = "Ready to scan"


def get_provider_options():
    """Get available LLM providers."""
    return ["Manus AI", "Browser Use", "OpenRouter", "Google Gemini"]


def get_model_options(provider: str):
    """Get models for selected provider."""
    models = {
        "Manus AI": [
            "claude-sonnet-4-20250514",
            "gpt-4o",
            "claude-3-5-sonnet-20241022",
        ],
        "Browser Use": ["default"],
        "OpenRouter": [
            "anthropic/claude-sonnet-4",
            "openai/gpt-4o",
            "google/gemini-2.0-flash-exp:free",
            "deepseek/deepseek-chat",
        ],
        "Google Gemini": [
            "gemini-2.5-flash",
            "gemini-2.0-flash",
            "gemini-1.5-flash",
        ],
    }
    return models.get(provider, ["default"])


def format_finding_html(finding: Finding) -> str:
    """Format a finding as HTML card."""
    severity_colors = {
        "critical": "#dc3545",
        "high": "#fd7e14", 
        "medium": "#ffc107",
        "low": "#28a745"
    }
    color = severity_colors.get(finding.severity, "#6c757d")
    
    return f"""
    <div style="border-left: 4px solid {color}; padding: 12px; margin: 8px 0; background: #f8f9fa; border-radius: 4px;">
        <div style="display: flex; justify-content: space-between; align-items: center;">
            <strong style="color: {color};">🚨 {finding.category.replace('_', ' ').title()}</strong>
            <span style="background: {color}; color: white; padding: 2px 8px; border-radius: 12px; font-size: 0.8em;">
                {finding.confidence*100:.0f}% {finding.severity.upper()}
            </span>
        </div>
        <p style="margin: 8px 0 4px 0;"><strong>Platform:</strong> {finding.platform.title()}</p>
        <p style="margin: 4px 0;"><strong>URL:</strong> <a href="{finding.url}" target="_blank">{finding.url[:60]}...</a></p>
        <p style="margin: 4px 0; color: #666;">{finding.description}</p>
        {f'<p style="margin: 4px 0; font-style: italic;">"{finding.text_content[:100]}..."</p>' if finding.text_content else ''}
    </div>
    """


def update_provider_models(provider: str):
    """Update model dropdown when provider changes."""
    models = get_model_options(provider)
    return gr.update(choices=models, value=models[0])


async def run_scan_async(
    provider: str,
    model: str,
    api_key: str,
    time_range: str,
    max_results: int,
    headless: bool,
):
    """Run the content scan asynchronously."""
    global current_monitor, findings_list, scan_status
    
    findings_list = []
    findings_html = ""
    
    # Map provider name to code
    provider_map = {
        "Manus AI": "manus",
        "Browser Use": "browser_use",
        "OpenRouter": "openrouter",
        "Google Gemini": "google",
    }
    
    current_monitor = SikhGuruContentMonitor(
        llm_provider=provider_map.get(provider, "browser_use"),
        model=model,
        api_key=api_key if api_key.strip() else None,
        headless=headless,
    )
    
    def on_finding(finding):
        findings_list.append(finding)
    
    def on_status(status):
        global scan_status
        scan_status = status
    
    try:
        report = await current_monitor.run_scan(
            time_range=time_range,
            max_results=int(max_results),
            on_finding=on_finding,
            on_status=on_status,
        )
        
        # Build findings HTML
        if findings_list:
            findings_html = "".join([format_finding_html(f) for f in findings_list])
        else:
            findings_html = "<p style='color: #28a745; text-align: center; padding: 20px;'>✅ No problematic content detected</p>"
        
        # Build summary
        summary = f"""
### Scan Complete

| Metric | Count |
|--------|-------|
| Total Flagged | {report.summary.total_flagged} |
| Hate Speech | {report.summary.hate_speech_count} |
| AI Generated | {report.summary.ai_generated_count} |
| Abusive Language | {report.summary.abusive_language_count} |
| High Confidence | {report.summary.high_confidence_count} |
"""
        
        return findings_html, summary, "✅ Scan completed successfully"
        
    except Exception as e:
        return f"<p style='color: red;'>Error: {str(e)}</p>", "", f"❌ Error: {str(e)}"


def run_scan_wrapper(provider, model, api_key, time_range, max_results, headless):
    """Wrapper to run async scan in sync context."""
    return asyncio.run(run_scan_async(provider, model, api_key, time_range, max_results, headless))


def download_html_report():
    """Generate and return HTML report for download."""
    global current_monitor
    if current_monitor and current_monitor.current_report:
        report_path = current_monitor.generate_report("html")
        return report_path
    return None


def download_json_report():
    """Generate and return JSON report for download."""
    global current_monitor
    if current_monitor and current_monitor.current_report:
        report_path = current_monitor.generate_report("json")
        return report_path
    return None


def create_dashboard():
    """Create the main dashboard UI."""
    
    with gr.Blocks(title="Sikh Guru Content Monitor") as dashboard:
        gr.Markdown("""
# 🛡️ Sikh Guru Content Monitor

Monitor social media for hateful or abusive content targeting Sikh Gurus. This tool searches Google Images 
for Facebook and Instagram posts, analyzes them for hate speech, AI-generated content, and abusive language.
        """)
        
        with gr.Row():
            # Left Panel - Controls
            with gr.Column(scale=1):
                gr.Markdown("### ⚙️ Scan Configuration")
                
                provider = gr.Dropdown(
                    choices=get_provider_options(),
                    value="Manus AI",
                    label="LLM Provider",
                )
                
                model = gr.Dropdown(
                    choices=["claude-sonnet-4-20250514", "gpt-4o", "claude-3-5-sonnet-20241022"],
                    value="claude-sonnet-4-20250514",
                    label="Model",
                )
                
                api_key = gr.Textbox(
                    label="API Key (optional)",
                    placeholder="Uses .env if empty",
                    type="password",
                )
                
                time_range = gr.Dropdown(
                    choices=list(TIME_RANGES.keys()),
                    value="Past week",
                    label="Time Range",
                )
                
                max_results = gr.Slider(
                    minimum=5,
                    maximum=50,
                    value=20,
                    step=5,
                    label="Max Results to Analyze",
                )
                
                headless = gr.Checkbox(
                    label="Run Headless (hide browser)",
                    value=False,
                )
                
                scan_btn = gr.Button("🔍 Start Scan", variant="primary", size="lg")
                
                status_text = gr.Textbox(
                    label="Status",
                    value="Ready to scan",
                    interactive=False,
                )
                
                gr.Markdown("### 📥 Export Reports")
                with gr.Row():
                    html_btn = gr.Button("📄 HTML Report")
                    json_btn = gr.Button("📋 JSON Report")
                
                report_file = gr.File(label="Download Report")
            
            # Right Panel - Results
            with gr.Column(scale=2):
                gr.Markdown("### 🔴 Live Findings")
                findings_display = gr.HTML(
                    value="<p style='color: #666; text-align: center; padding: 40px;'>No scan results yet. Click 'Start Scan' to begin.</p>"
                )
                
                gr.Markdown("### 📊 Summary")
                summary_display = gr.Markdown("")
        
        # Event handlers
        provider.change(
            fn=update_provider_models,
            inputs=[provider],
            outputs=[model],
        )
        
        scan_btn.click(
            fn=run_scan_wrapper,
            inputs=[provider, model, api_key, time_range, max_results, headless],
            outputs=[findings_display, summary_display, status_text],
        )
        
        html_btn.click(
            fn=download_html_report,
            outputs=[report_file],
        )
        
        json_btn.click(
            fn=download_json_report,
            outputs=[report_file],
        )
        
        # Instructions
        gr.Markdown("""
---
### 📖 How It Works

1. **Select Provider**: Choose your LLM provider (Browser Use recommended for best results)
2. **Configure Time Range**: Filter for recent posts only
3. **Start Scan**: The agent will search Google Images for social media posts
4. **Review Findings**: Each flagged item shows category, confidence, and details
5. **Export Report**: Download detailed HTML or JSON reports

### 🎯 Detection Categories

| Category | Description | Threshold |
|----------|-------------|-----------|
| Hate Speech | Direct hateful content | 70%+ |
| AI Generated | Fake/manipulated images | 60%+ |
| Abusive Language | Offensive text | 70%+ |
| Inappropriate Image | Disrespectful imagery | 80%+ |
        """)
    
    return dashboard


if __name__ == "__main__":
    dashboard = create_dashboard()
    dashboard.launch(server_port=7861)  # Different port from main gradio demo
