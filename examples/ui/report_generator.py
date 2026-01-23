"""
Report Generator for Sikh Guru Content Monitor

This module handles:
- Report data models
- Evidence collection and storage
- Report generation in multiple formats (HTML, JSON, PDF)
"""

import os
import json
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional
from pathlib import Path


@dataclass
class Finding:
    """Individual finding with evidence."""
    id: str
    url: str
    platform: str
    category: str
    confidence: float
    description: str
    text_content: str = ""
    image_description: str = ""
    screenshot_path: Optional[str] = None
    detected_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> dict:
        return asdict(self)
    
    @property
    def severity(self) -> str:
        """Get severity level based on confidence."""
        if self.confidence >= 0.9:
            return "critical"
        elif self.confidence >= 0.7:
            return "high"
        elif self.confidence >= 0.5:
            return "medium"
        else:
            return "low"


@dataclass
class ReportSummary:
    """Summary statistics for the report."""
    total_scanned: int = 0
    total_flagged: int = 0
    hate_speech_count: int = 0
    ai_generated_count: int = 0
    abusive_language_count: int = 0
    inappropriate_image_count: int = 0
    high_confidence_count: int = 0
    platforms_scanned: list = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass 
class Report:
    """Complete scan report with findings and summary."""
    scan_id: str
    scan_started: str
    scan_completed: str = ""
    search_query: str = ""
    time_range: str = ""
    findings: list[Finding] = field(default_factory=list)
    summary: ReportSummary = field(default_factory=ReportSummary)
    
    def add_finding(self, finding: Finding):
        """Add a finding and update summary."""
        self.findings.append(finding)
        self.summary.total_flagged += 1
        
        # Update category counts
        if finding.category == "hate_speech":
            self.summary.hate_speech_count += 1
        elif finding.category == "ai_generated":
            self.summary.ai_generated_count += 1
        elif finding.category == "abusive_language":
            self.summary.abusive_language_count += 1
        elif finding.category == "inappropriate_image":
            self.summary.inappropriate_image_count += 1
        
        # Update high confidence count
        if finding.confidence >= 0.7:
            self.summary.high_confidence_count += 1
        
        # Track platforms
        if finding.platform not in self.summary.platforms_scanned:
            self.summary.platforms_scanned.append(finding.platform)
    
    def to_dict(self) -> dict:
        return {
            "scan_id": self.scan_id,
            "scan_started": self.scan_started,
            "scan_completed": self.scan_completed,
            "search_query": self.search_query,
            "time_range": self.time_range,
            "findings": [f.to_dict() for f in self.findings],
            "summary": self.summary.to_dict(),
        }
    
    def finalize(self):
        """Mark the report as complete."""
        self.scan_completed = datetime.now().isoformat()
        self.summary.total_scanned = len(self.findings)


class ReportGenerator:
    """Generates reports in various formats."""
    
    def __init__(self, output_dir: str = "reports"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.evidence_dir = self.output_dir / "evidence"
        self.evidence_dir.mkdir(parents=True, exist_ok=True)
    
    def generate_json_report(self, report: Report) -> str:
        """Generate JSON report file."""
        filename = f"report_{report.scan_id}.json"
        filepath = self.output_dir / filename
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(report.to_dict(), f, indent=2, ensure_ascii=False)
        
        return str(filepath)
    
    def generate_html_report(self, report: Report) -> str:
        """Generate HTML report with embedded evidence."""
        filename = f"report_{report.scan_id}.html"
        filepath = self.output_dir / filename
        
        html_content = self._build_html_report(report)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        return str(filepath)
    
    def _build_html_report(self, report: Report) -> str:
        """Build HTML content for the report."""
        findings_html = ""
        for i, finding in enumerate(report.findings, 1):
            severity_color = {
                "critical": "#dc3545",
                "high": "#fd7e14",
                "medium": "#ffc107",
                "low": "#28a745"
            }.get(finding.severity, "#6c757d")
            
            findings_html += f"""
            <div class="finding" style="border-left: 4px solid {severity_color}; padding: 15px; margin: 15px 0; background: #f8f9fa;">
                <h3>Finding #{i} - {finding.category.replace('_', ' ').title()}</h3>
                <p><strong>Confidence:</strong> {finding.confidence*100:.1f}% ({finding.severity.upper()})</p>
                <p><strong>Platform:</strong> {finding.platform.title()}</p>
                <p><strong>URL:</strong> <a href="{finding.url}" target="_blank">{finding.url[:80]}...</a></p>
                <p><strong>Description:</strong> {finding.description}</p>
                <p><strong>Detected:</strong> {finding.detected_at}</p>
                {f'<p><strong>Text Content:</strong> {finding.text_content}</p>' if finding.text_content else ''}
            </div>
            """
        
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Content Monitor Report - {report.scan_id}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 1200px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 10px; margin-bottom: 30px; }}
        .summary {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin-bottom: 30px; }}
        .stat-card {{ background: white; border: 1px solid #e9ecef; border-radius: 8px; padding: 20px; text-align: center; }}
        .stat-value {{ font-size: 2.5em; font-weight: bold; color: #667eea; }}
        .stat-label {{ color: #6c757d; margin-top: 5px; }}
        .findings {{ margin-top: 30px; }}
        h1 {{ margin: 0; }}
        .meta {{ opacity: 0.9; margin-top: 10px; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>🛡️ Sikh Guru Content Monitor Report</h1>
        <div class="meta">
            <p>Scan ID: {report.scan_id}</p>
            <p>Started: {report.scan_started} | Completed: {report.scan_completed}</p>
            <p>Query: {report.search_query} | Time Range: {report.time_range}</p>
        </div>
    </div>
    
    <div class="summary">
        <div class="stat-card">
            <div class="stat-value">{report.summary.total_flagged}</div>
            <div class="stat-label">Total Flagged</div>
        </div>
        <div class="stat-card">
            <div class="stat-value" style="color: #dc3545;">{report.summary.hate_speech_count}</div>
            <div class="stat-label">Hate Speech</div>
        </div>
        <div class="stat-card">
            <div class="stat-value" style="color: #fd7e14;">{report.summary.ai_generated_count}</div>
            <div class="stat-label">AI Generated</div>
        </div>
        <div class="stat-card">
            <div class="stat-value" style="color: #ffc107;">{report.summary.abusive_language_count}</div>
            <div class="stat-label">Abusive Language</div>
        </div>
        <div class="stat-card">
            <div class="stat-value" style="color: #17a2b8;">{report.summary.high_confidence_count}</div>
            <div class="stat-label">High Confidence</div>
        </div>
    </div>
    
    <div class="findings">
        <h2>📋 Detailed Findings</h2>
        {findings_html if findings_html else '<p>No problematic content detected.</p>'}
    </div>
    
    <footer style="margin-top: 50px; padding-top: 20px; border-top: 1px solid #e9ecef; color: #6c757d; text-align: center;">
        <p>Generated by Sikh Guru Content Monitor</p>
    </footer>
</body>
</html>"""

    def save_evidence(self, finding_id: str, screenshot_data: bytes) -> str:
        """Save screenshot evidence."""
        filename = f"evidence_{finding_id}.png"
        filepath = self.evidence_dir / filename
        
        with open(filepath, 'wb') as f:
            f.write(screenshot_data)
        
        return str(filepath)


def create_new_report(search_query: str = "", time_range: str = "Past week") -> Report:
    """Create a new report with generated ID."""
    import uuid
    return Report(
        scan_id=str(uuid.uuid4())[:8],
        scan_started=datetime.now().isoformat(),
        search_query=search_query,
        time_range=time_range,
    )
