"""
Slack notification service for sending assignment alerts and team updates.
Supports both webhook (simple) and Bot API (advanced) methods.
"""
import httpx
import os
import logging
from typing import Optional, Dict, List
from datetime import datetime

logger = logging.getLogger(__name__)


class SlackService:
    """
    Service for sending Slack notifications.
    
    Supports:
    - Assignment notifications (channel + DM)
    - Rich message formatting with Block Kit
    - Interactive buttons
    - Priority-based styling
    - Team visibility
    - Daily/weekly summaries
    """
    
    def __init__(self):
        """Initialize Slack service with webhook and bot configuration."""
        self.webhook_url = os.getenv("SLACK_WEBHOOK_URL", "")
        self.bot_token = os.getenv("SLACK_BOT_TOKEN", "")  # For advanced features (future)
        self.channel = os.getenv("SLACK_CHANNEL", "#engineering")
        self.enabled = os.getenv("SLACK_NOTIFICATIONS_ENABLED", "false").lower() == "true"
        self.send_dm = os.getenv("SLACK_SEND_DM", "false").lower() == "true"
        
        if not self.enabled:
            logger.info("Slack notifications are disabled")
    
    def _create_assignment_message(
        self,
        issue_title: str,
        issue_url: str,
        developer_name: str,
        developer_username: str,
        priority_score: int,
        skillset: str,
        issue_description: Optional[str] = None
    ) -> Dict:
        """
        Create rich Slack message with blocks for assignment notification.
        
        Uses Slack Block Kit for rich formatting with:
        - Header block
        - Section blocks with fields
        - Color-coded attachments based on priority
        - Action buttons for quick access
        
        Args:
            issue_title: Title of the issue
            issue_url: GitHub URL of the issue
            developer_name: Full name of developer
            developer_username: GitHub username (for @mention)
            priority_score: Priority score (0-100+)
            skillset: Required skillset
            issue_description: Optional issue description
            
        Returns:
            Dictionary with Slack message payload
        """
        # Determine priority color and label
        if priority_score >= 50:
            priority_color = "#dc2626"  # Red (High)
            priority_label = "🔴 High Priority"
            priority_emoji = "🚨"
        elif priority_score >= 20:
            priority_color = "#f59e0b"  # Orange (Medium)
            priority_label = "🟠 Medium Priority"
            priority_emoji = "⚡"
        else:
            priority_color = "#10b981"  # Green (Low)
            priority_label = "🟢 Low Priority"
            priority_emoji = "📋"
        
        # Truncate description if too long
        description_preview = ""
        if issue_description:
            description_preview = issue_description[:300]
            if len(issue_description) > 300:
                description_preview += "..."
        
        # Create message blocks
        message = {
            "text": f"{priority_emoji} New Issue Assigned to {developer_name}",
            "blocks": [
                {
                    "type": "header",
                    "text": {
                        "type": "plain_text",
                        "text": f"{priority_emoji} New Issue Assigned"
                    }
                },
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"*{issue_title}*"
                    }
                },
                {
                    "type": "section",
                    "fields": [
                        {
                            "type": "mrkdwn",
                            "text": f"*Assigned to:*\n@{developer_username} ({developer_name})"
                        },
                        {
                            "type": "mrkdwn",
                            "text": f"*Priority:*\n{priority_label} ({priority_score})"
                        },
                        {
                            "type": "mrkdwn",
                            "text": f"*Skillset:*\n{skillset.title()}"
                        },
                        {
                            "type": "mrkdwn",
                            "text": f"*Issue #:*\n<{issue_url}|View on GitHub>"
                        }
                    ]
                }
            ],
            "attachments": [
                {
                    "color": priority_color,
                    "blocks": []
                }
            ]
        }
        
        # Add description if available
        if description_preview:
            message["attachments"][0]["blocks"].append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Description:*\n{description_preview}"
                }
            })
        
        # Add action buttons
        message["attachments"][0]["blocks"].append({
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {
                        "type": "plain_text",
                        "text": "View Issue on GitHub"
                    },
                    "url": issue_url,
                    "style": "primary"
                }
            ]
        })
        
        return message
    
    async def notify_assignment(
        self,
        issue_title: str,
        issue_url: str,
        developer_name: str,
        developer_username: str,
        priority_score: int,
        skillset: str,
        issue_description: Optional[str] = None,
        send_dm: Optional[bool] = None
    ) -> bool:
        """
        Send Slack notification when issue is assigned.
        
        Args:
            issue_title: Title of the assigned issue
            issue_url: GitHub URL of the issue
            developer_name: Name of the developer
            developer_username: GitHub username (for @mention)
            priority_score: Priority score of the issue
            skillset: Required skillset
            issue_description: Optional issue description
            send_dm: If True, also send DM to developer (requires Bot API)
            
        Returns:
            True if notification sent successfully, False otherwise
        """
        if not self.enabled:
            logger.info("Slack notifications disabled, skipping")
            return False
        
        if not self.webhook_url:
            logger.warning("Slack webhook URL not configured")
            return False
        
        try:
            # Create message
            message = self._create_assignment_message(
                issue_title, issue_url, developer_name, developer_username,
                priority_score, skillset, issue_description
            )
            
            # Send to channel via webhook
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.webhook_url,
                    json=message,
                    timeout=10.0
                )
                response.raise_for_status()
            
            logger.info(f"Slack notification sent to {self.channel}")
            
            # Optionally send DM (requires Bot API - future feature)
            should_send_dm = send_dm if send_dm is not None else self.send_dm
            if should_send_dm and self.bot_token:
                await self._send_dm(
                    developer_username,
                    message
                )
            
            return True
            
        except httpx.HTTPStatusError as e:
            logger.error(f"Slack API error: {e.response.status_code} - {e.response.text}")
            return False
        except Exception as e:
            logger.error(f"Failed to send Slack notification: {e}")
            return False
    
    async def _send_dm(
        self,
        username: str,
        message: Dict
    ) -> bool:
        """
        Send direct message to user (requires Bot API).
        
        This is a placeholder for future Bot API implementation.
        Requires Slack Bot Token and user lookup.
        
        Args:
            username: GitHub username (will need to map to Slack user)
            message: Message payload
            
        Returns:
            True if DM sent successfully
        """
        # TODO: Implement using Slack Web API
        # Requires:
        # 1. Map GitHub username to Slack user ID (users.lookupByEmail or custom mapping)
        # 2. Use chat.postMessage with user ID
        # 3. Handle errors gracefully
        
        logger.info(f"DM feature requires Bot API - not yet implemented for {username}")
        return False
    
    async def notify_team_summary(
        self,
        assignments: List[Dict],
        unassigned_count: int,
        team_stats: Dict
    ) -> bool:
        """
        Send daily/weekly team summary to channel.
        
        Args:
            assignments: List of recent assignments with details
            unassigned_count: Number of unassigned issues
            team_stats: Team statistics (total assignments, active developers, etc.)
            
        Returns:
            True if notification sent successfully
        """
        if not self.enabled:
            return False
        
        if not self.webhook_url:
            logger.warning("Slack webhook URL not configured")
            return False
        
        try:
            # Create summary message
            date_str = datetime.now().strftime("%B %d, %Y")
            
            # Build assignments list (top 10)
            assignments_text = ""
            for assignment in assignments[:10]:
                assignments_text += f"• {assignment.get('issue_title', 'N/A')[:50]} → @{assignment.get('developer_username', 'N/A')}\n"
            
            if not assignments_text:
                assignments_text = "No assignments today"
            
            # Create message blocks
            message = {
                "text": f"📊 Daily Assignment Summary - {date_str}",
                "blocks": [
                    {
                        "type": "header",
                        "text": {
                            "type": "plain_text",
                            "text": f"📊 Daily Assignment Summary"
                        }
                    },
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": f"*{date_str}*"
                        }
                    },
                    {
                        "type": "section",
                        "fields": [
                            {
                                "type": "mrkdwn",
                                "text": f"*Total Assignments:*\n{team_stats.get('total_assignments', 0)}"
                            },
                            {
                                "type": "mrkdwn",
                                "text": f"*Active Developers:*\n{team_stats.get('active_developers', 0)}"
                            },
                            {
                                "type": "mrkdwn",
                                "text": f"*Unassigned Issues:*\n{unassigned_count}"
                            }
                        ]
                    },
                    {
                        "type": "divider"
                    },
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": f"*Recent Assignments:*\n{assignments_text}"
                        }
                    }
                ]
            }
            
            # Add warning if unassigned issues
            if unassigned_count > 0:
                message["blocks"].append({
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"⚠️ *{unassigned_count} issues need assignment!*"
                    }
                })
            
            # Send to channel
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.webhook_url,
                    json=message,
                    timeout=10.0
                )
                response.raise_for_status()
            
            logger.info(f"Team summary sent to {self.channel}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send team summary: {e}")
            return False
    
    async def notify_escalation(
        self,
        issue_title: str,
        issue_url: str,
        issue_number: int,
        priority_score: int,
        reason: str = "High priority issue unassigned for 24+ hours"
    ) -> bool:
        """
        Send escalation notification for urgent unassigned issues.
        
        Args:
            issue_title: Title of the issue
            issue_url: GitHub URL
            issue_number: Issue number
            priority_score: Priority score
            reason: Reason for escalation
            
        Returns:
            True if notification sent successfully
        """
        if not self.enabled:
            return False
        
        if not self.webhook_url:
            return False
        
        try:
            message = {
                "text": f"🚨 Escalation: Unassigned High Priority Issue",
                "blocks": [
                    {
                        "type": "header",
                        "text": {
                            "type": "plain_text",
                            "text": "🚨 Escalation Required"
                        }
                    },
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": f"*{issue_title}*"
                        }
                    },
                    {
                        "type": "section",
                        "fields": [
                            {
                                "type": "mrkdwn",
                                "text": f"*Issue #:*\n#{issue_number}"
                            },
                            {
                                "type": "mrkdwn",
                                "text": f"*Priority:*\n{priority_score}"
                            },
                            {
                                "type": "mrkdwn",
                                "text": f"*Reason:*\n{reason}"
                            }
                        ]
                    },
                    {
                        "type": "actions",
                        "elements": [
                            {
                                "type": "button",
                                "text": {
                                    "type": "plain_text",
                                    "text": "View Issue"
                                },
                                "url": issue_url,
                                "style": "danger"
                            }
                        ]
                    }
                ]
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.webhook_url,
                    json=message,
                    timeout=10.0
                )
                response.raise_for_status()
            
            logger.info(f"Escalation notification sent to {self.channel}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send escalation notification: {e}")
            return False
