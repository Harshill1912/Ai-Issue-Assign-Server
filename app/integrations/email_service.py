"""
Email notification service for sending assignment alerts and reports.
Supports SMTP for sending emails.
"""
import smtplib
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional, Dict, List
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class EmailService:
    """
    Service for sending email notifications.
    
    Supports:
    - Assignment notifications
    - Daily/weekly digests
    - Escalation alerts
    - Reports
    """
    
    def __init__(self):
        """Initialize email service with SMTP configuration."""
        self.smtp_server = os.getenv("SMTP_SERVER", "smtp.gmail.com")
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.sender_email = os.getenv("SENDER_EMAIL", "")
        self.sender_password = os.getenv("SENDER_PASSWORD", "")
        self.sender_name = os.getenv("SENDER_NAME", "IssueAssign System")
        self.enabled = os.getenv("EMAIL_NOTIFICATIONS_ENABLED", "false").lower() == "true"
        
        if not self.enabled:
            logger.info("Email notifications are disabled")
    
    def _create_assignment_email(self, issue_title: str, issue_url: str, 
                                 developer_name: str, priority_score: int,
                                 skillset: str, issue_description: Optional[str] = None) -> MIMEMultipart:
        """Create HTML email for assignment notification."""
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"New Issue Assigned: {issue_title[:50]}"
        msg["From"] = f"{self.sender_name} <{self.sender_email}>"
        
        # Plain text version
        text = f"""
You've been assigned a new issue!

Issue: {issue_title}
Priority Score: {priority_score}
Skillset: {skillset}

View on GitHub: {issue_url}

This is an automated notification from IssueAssign System.
"""
        
        # HTML version
        priority_color = "#dc2626" if priority_score >= 50 else "#f59e0b" if priority_score >= 20 else "#10b981"
        priority_label = "High" if priority_score >= 50 else "Medium" if priority_score >= 20 else "Low"
        
        html = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 8px 8px 0 0; }}
        .content {{ background: #f9fafb; padding: 30px; border-radius: 0 0 8px 8px; }}
        .issue-card {{ background: white; border-left: 4px solid {priority_color}; padding: 20px; margin: 20px 0; border-radius: 4px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .priority-badge {{ display: inline-block; padding: 4px 12px; border-radius: 12px; font-size: 12px; font-weight: bold; background: {priority_color}; color: white; }}
        .button {{ display: inline-block; padding: 12px 24px; background: #667eea; color: white; text-decoration: none; border-radius: 6px; margin-top: 15px; }}
        .footer {{ text-align: center; margin-top: 30px; padding-top: 20px; border-top: 1px solid #e5e7eb; color: #6b7280; font-size: 12px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1 style="margin: 0;">🎯 New Issue Assigned</h1>
        </div>
        <div class="content">
            <p>Hello <strong>{developer_name}</strong>,</p>
            <p>You've been assigned a new issue to work on:</p>
            
            <div class="issue-card">
                <h2 style="margin-top: 0; color: #1f2937;">{issue_title}</h2>
                <p><strong>Priority:</strong> <span class="priority-badge">{priority_label} ({priority_score})</span></p>
                <p><strong>Skillset Required:</strong> {skillset.title()}</p>
                {f'<p><strong>Description:</strong> {issue_description[:200]}...</p>' if issue_description else ''}
                <a href="{issue_url}" class="button">View Issue on GitHub</a>
            </div>
            
            <p style="margin-top: 20px;">Please review the issue and update your status accordingly.</p>
        </div>
        <div class="footer">
            <p>This is an automated notification from IssueAssign System</p>
            <p>You can manage your notification preferences in the system dashboard.</p>
        </div>
    </div>
</body>
</html>
"""
        
        part1 = MIMEText(text, "plain")
        part2 = MIMEText(html, "html")
        
        msg.attach(part1)
        msg.attach(part2)
        
        return msg
    
    async def send_assignment_notification(
        self, 
        developer_email: str,
        issue_title: str,
        issue_url: str,
        developer_name: str,
        priority_score: int,
        skillset: str,
        issue_description: Optional[str] = None
    ) -> bool:
        """
        Send email notification when issue is assigned.
        
        Args:
            developer_email: Email address of the developer
            issue_title: Title of the assigned issue
            issue_url: GitHub URL of the issue
            developer_name: Name of the developer
            priority_score: Priority score of the issue
            skillset: Required skillset
            issue_description: Optional issue description
            
        Returns:
            True if email sent successfully, False otherwise
        """
        if not self.enabled:
            logger.info("Email notifications disabled, skipping")
            return False
        
        if not self.sender_email or not self.sender_password:
            logger.warning("Email credentials not configured")
            return False
        
        try:
            msg = self._create_assignment_email(
                issue_title, issue_url, developer_name, 
                priority_score, skillset, issue_description
            )
            msg["To"] = developer_email
            
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.sender_email, self.sender_password)
                server.send_message(msg)
            
            logger.info(f"Assignment notification email sent to {developer_email}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send assignment email: {e}")
            return False
    
    async def send_daily_digest(
        self,
        manager_email: str,
        assignments: List[Dict],
        unassigned_count: int,
        team_stats: Dict
    ) -> bool:
        """
        Send daily digest email to managers.
        
        Args:
            manager_email: Email address of the manager
            assignments: List of assignments made today
            unassigned_count: Number of unassigned issues
            team_stats: Team statistics (total assignments, active developers, etc.)
            
        Returns:
            True if email sent successfully, False otherwise
        """
        if not self.enabled:
            return False
        
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = f"Daily Assignment Digest - {datetime.now().strftime('%B %d, %Y')}"
            msg["From"] = f"{self.sender_name} <{self.sender_email}>"
            msg["To"] = manager_email
            
            # Create HTML digest
            html = self._create_digest_html(assignments, unassigned_count, team_stats)
            
            part = MIMEText(html, "html")
            msg.attach(part)
            
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.sender_email, self.sender_password)
                server.send_message(msg)
            
            logger.info(f"Daily digest sent to {manager_email}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send daily digest: {e}")
            return False
    
    def _create_digest_html(self, assignments: List[Dict], unassigned_count: int, team_stats: Dict) -> str:
        """Create HTML for daily digest email."""
        assignments_html = ""
        for assignment in assignments[:10]:  # Show top 10
            assignments_html += f"""
            <tr>
                <td>{assignment.get('issue_title', 'N/A')[:50]}</td>
                <td>{assignment.get('developer_name', 'N/A')}</td>
                <td>{assignment.get('priority_score', 0)}</td>
            </tr>
            """
        
        return f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 700px; margin: 0 auto; padding: 20px; }}
        .header {{ background: #667eea; color: white; padding: 20px; border-radius: 8px 8px 0 0; }}
        .stats {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 15px; margin: 20px 0; }}
        .stat-card {{ background: white; padding: 15px; border-radius: 6px; text-align: center; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .stat-number {{ font-size: 32px; font-weight: bold; color: #667eea; }}
        .stat-label {{ color: #6b7280; font-size: 14px; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid #e5e7eb; }}
        th {{ background: #f9fafb; font-weight: 600; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1 style="margin: 0;">📊 Daily Assignment Digest</h1>
            <p style="margin: 5px 0 0 0;">{datetime.now().strftime('%B %d, %Y')}</p>
        </div>
        <div style="background: #f9fafb; padding: 30px; border-radius: 0 0 8px 8px;">
            <div class="stats">
                <div class="stat-card">
                    <div class="stat-number">{team_stats.get('total_assignments', 0)}</div>
                    <div class="stat-label">Total Assignments</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">{team_stats.get('active_developers', 0)}</div>
                    <div class="stat-label">Active Developers</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">{unassigned_count}</div>
                    <div class="stat-label">Unassigned Issues</div>
                </div>
            </div>
            
            <h3>Recent Assignments</h3>
            <table>
                <thead>
                    <tr>
                        <th>Issue</th>
                        <th>Developer</th>
                        <th>Priority</th>
                    </tr>
                </thead>
                <tbody>
                    {assignments_html if assignments_html else '<tr><td colspan="3">No assignments today</td></tr>'}
                </tbody>
            </table>
            
            {f'<p style="color: #dc2626; font-weight: bold;">⚠️ {unassigned_count} issues need assignment!</p>' if unassigned_count > 0 else ''}
        </div>
    </div>
</body>
</html>
"""
