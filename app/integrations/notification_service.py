"""
Unified notification service that orchestrates all notification channels.
"""
import os
import logging
from typing import Optional, Dict
from sqlalchemy.orm import Session

from app.integrations.email_service import EmailService
from app.integrations.slack_service import SlackService
from app.models import Developer, Issue, IssueAssignment

logger = logging.getLogger(__name__)


class NotificationService:
    """
    Central service for sending notifications through various channels.
    
    Currently supports:
    - Email notifications
    - Slack notifications
    
    Future support:
    - Calendar integration
    - SMS notifications
    """
    
    def __init__(self):
        """Initialize notification service with all available channels."""
        self.email_service = EmailService()
        self.slack_service = SlackService()
        # Future: self.calendar_service = CalendarService()
    
    async def notify_assignment(
        self,
        db: Session,
        assignment: IssueAssignment,
        issue: Issue,
        developer: Developer
    ) -> Dict[str, bool]:
        """
        Send notifications when an issue is assigned.
        
        Args:
            db: Database session
            assignment: The assignment record
            issue: The assigned issue
            developer: The developer assigned to the issue
            
        Returns:
            Dictionary with notification status for each channel
        """
        results = {
            "email": False,
            "slack": False,
            "calendar": False
        }
        
        # Get developer email (if available in database)
        # For now, we'll construct it from GitHub username or use a default
        developer_email = self._get_developer_email(db, developer)
        
        if developer_email:
            # Send email notification
            email_sent = await self.email_service.send_assignment_notification(
                developer_email=developer_email,
                issue_title=issue.title,
                issue_url=issue.url or f"https://github.com/{os.getenv('GITHUB_OWNER')}/{os.getenv('GITHUB_REPO')}/issues/{issue.github_issue_id}",
                developer_name=developer.name,
                priority_score=issue.priority_score or 0,
                skillset=developer.skillset.value,
                issue_description=issue.description
            )
            results["email"] = email_sent
        
        # Send Slack notification
        if os.getenv("SLACK_NOTIFICATIONS_ENABLED", "false").lower() == "true":
            slack_sent = await self.slack_service.notify_assignment(
                issue_title=issue.title,
                issue_url=issue.url or f"https://github.com/{os.getenv('GITHUB_OWNER')}/{os.getenv('GITHUB_REPO')}/issues/{issue.github_issue_id}",
                developer_name=developer.name,
                developer_username=developer.github_username,
                priority_score=issue.priority_score or 0,
                skillset=developer.skillset.value,
                issue_description=issue.description,
                send_dm=os.getenv("SLACK_SEND_DM", "false").lower() == "true"
            )
            results["slack"] = slack_sent
        
        # Future: Add Calendar event
        # if os.getenv("CALENDAR_ENABLED", "false") == "true":
        #     results["calendar"] = await self.calendar_service.create_event(...)
        
        return results
    
    def _get_developer_email(self, db: Session, developer: Developer) -> Optional[str]:
        """
        Get developer email address.
        
        For now, constructs email from GitHub username or uses default domain.
        In production, you'd want to store email in the Developer model.
        
        Args:
            db: Database session
            developer: Developer object
            
        Returns:
            Email address or None
        """
        # Option 1: If email is stored in Developer model (future enhancement)
        # if hasattr(developer, 'email') and developer.email:
        #     return developer.email
        
        # Option 2: Construct from GitHub username + domain
        email_domain = os.getenv("DEVELOPER_EMAIL_DOMAIN", "")
        if email_domain and developer.github_username:
            return f"{developer.github_username}@{email_domain}"
        
        # Option 3: Use default notification email (for testing)
        default_email = os.getenv("DEFAULT_NOTIFICATION_EMAIL", "")
        if default_email:
            logger.info(f"Using default notification email: {default_email}")
            return default_email
        
        logger.warning(f"No email found for developer {developer.name}")
        return None
    
    async def notify_escalation(
        self,
        db: Session,
        issue: Issue,
        reason: str = "High priority issue unassigned for 24+ hours"
    ) -> bool:
        """
        Send escalation notification for urgent unassigned issues.
        
        Args:
            db: Database session
            issue: The issue that needs escalation
            reason: Reason for escalation
            
        Returns:
            True if notification sent successfully
        """
        manager_email = os.getenv("MANAGER_EMAIL", "")
        if not manager_email:
            logger.warning("Manager email not configured, skipping escalation")
            return False
        
        # Send escalation notification via Slack
        if os.getenv("SLACK_NOTIFICATIONS_ENABLED", "false").lower() == "true":
            slack_sent = await self.slack_service.notify_escalation(
                issue_title=issue.title,
                issue_url=issue.url or f"https://github.com/{os.getenv('GITHUB_OWNER')}/{os.getenv('GITHUB_REPO')}/issues/{issue.github_issue_id}",
                issue_number=issue.github_issue_id,
                priority_score=issue.priority_score or 0,
                reason=reason
            )
            if slack_sent:
                return True
        
        # Create escalation email (future)
        # This would use email_service.send_escalation_notification()
        logger.warning(f"Escalation needed for issue {issue.id}: {reason}")
        return False

    # ========================================================================
    # Task Notification Methods (for Linear-like task platform)
    # ========================================================================

    async def notify_task_assigned(
        self,
        db: Session,
        task,
        developer: Developer
    ) -> Dict[str, bool]:
        """
        Send notification when task is assigned.
        
        Args:
            db: Database session
            task: Task object
            developer: Developer assigned to the task
            
        Returns:
            Dictionary with notification status
        """
        results = {"email": False, "slack": False}
        
        # Skip if notifications disabled
        if os.getenv("NOTIFY_TASK_ASSIGNED", "true").lower() != "true":
            return results
        
        developer_email = self._get_developer_email(db, developer)
        
        if developer_email:
            try:
                await self.email_service.send_assignment_notification(
                    developer_email=developer_email,
                    issue_title=f"Task {task.task_key}: {task.title}",
                    issue_url=f"http://localhost:3000/tasks/{task.id}",
                    developer_name=developer.name,
                    priority_score=0,  # Tasks have priority enum, not score
                    skillset="task",
                    issue_description=task.description or "No description"
                )
                results["email"] = True
            except Exception as e:
                logger.error(f"Error sending task assignment email: {e}")
        
        # Send Slack notification
        if os.getenv("SLACK_NOTIFICATIONS_ENABLED", "false").lower() == "true":
            try:
                await self.slack_service.notify_assignment(
                    issue_title=f"Task {task.task_key}: {task.title}",
                    issue_url=f"http://localhost:3000/tasks/{task.id}",
                    developer_name=developer.name,
                    developer_username=developer.github_username,
                    priority_score={"low": 10, "medium": 30, "high": 50, "urgent": 100}.get(task.priority.value, 30),
                    skillset="task",
                    issue_description=task.description or "No description",
                    send_dm=False
                )
                results["slack"] = True
            except Exception as e:
                logger.error(f"Error sending task assignment Slack: {e}")
        
        return results

    async def notify_task_status_changed(
        self,
        db: Session,
        task,
        old_status: str,
        new_status: str
    ) -> bool:
        """
        Send notification when task status changes.
        
        Args:
            db: Database session
            task: Task object
            old_status: Previous status
            new_status: New status
            
        Returns:
            True if any notification sent
        """
        if not task.assignee_id:
            return False
        
        assignee = db.query(Developer).filter(Developer.id == task.assignee_id).first()
        if not assignee:
            return False
        
        # Only notify if status change is significant
        notify_statuses = {"in_progress", "in_review", "done"}
        if new_status not in notify_statuses:
            return False
        
        if os.getenv("SLACK_NOTIFICATIONS_ENABLED", "false").lower() == "true":
            try:
                emoji = {"in_progress": "🚀", "in_review": "👀", "done": "✅"}.get(new_status, "📝")
                await self.slack_service.notify_assignment(
                    issue_title=f"{emoji} Task {task.task_key}: {new_status.replace('_', ' ').title()}",
                    issue_url=f"http://localhost:3000/tasks/{task.id}",
                    developer_name=assignee.name,
                    developer_username=assignee.github_username,
                    priority_score=0,
                    skillset="task",
                    issue_description=f"Status changed to {new_status.replace('_', ' ')}",
                    send_dm=False
                )
                return True
            except Exception as e:
                logger.error(f"Error sending task status change notification: {e}")
        
        return False

    async def notify_task_in_review(
        self,
        db: Session,
        task,
        pr_data: Dict
    ) -> bool:
        """
        Send notification when task moves to in_review (PR opened).
        
        Args:
            db: Database session
            task: Task object
            pr_data: PR details from GitHub webhook
            
        Returns:
            True if notification sent
        """
        if not task.assignee_id:
            return False
        
        if os.getenv("NOTIFY_TASK_IN_REVIEW", "true").lower() != "true":
            return False
        
        assignee = db.query(Developer).filter(Developer.id == task.assignee_id).first()
        if not assignee:
            return False
        
        pr_number = pr_data.get("number", "?")
        pr_title = pr_data.get("title", "")
        
        if os.getenv("SLACK_NOTIFICATIONS_ENABLED", "false").lower() == "true":
            try:
                await self.slack_service.notify_assignment(
                    issue_title=f"👀 Task {task.task_key}: In Review (PR #{pr_number})",
                    issue_url=f"http://localhost:3000/tasks/{task.id}",
                    developer_name=assignee.name,
                    developer_username=assignee.github_username,
                    priority_score=0,
                    skillset="task",
                    issue_description=f"PR opened: {pr_title}",
                    send_dm=False
                )
                return True
            except Exception as e:
                logger.error(f"Error sending task in_review notification: {e}")
        
        return False

    async def notify_task_completed(
        self,
        db: Session,
        task
    ) -> bool:
        """
        Send notification when task is completed.
        
        Args:
            db: Database session
            task: Task object
            
        Returns:
            True if notification sent
        """
        if os.getenv("NOTIFY_TASK_COMPLETED", "true").lower() != "true":
            return False
        
        if task.assignee_id:
            assignee = db.query(Developer).filter(Developer.id == task.assignee_id).first()
            if assignee and os.getenv("SLACK_NOTIFICATIONS_ENABLED", "false").lower() == "true":
                try:
                    await self.slack_service.notify_assignment(
                        issue_title=f"✅ Task {task.task_key}: Completed",
                        issue_url=f"http://localhost:3000/tasks/{task.id}",
                        developer_name=assignee.name,
                        developer_username=assignee.github_username,
                        priority_score=0,
                        skillset="task",
                        issue_description=f"{task.title} has been completed!",
                        send_dm=False
                    )
                    return True
                except Exception as e:
                    logger.error(f"Error sending task completed notification: {e}")
        
        return False
