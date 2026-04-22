"""
GitHub webhook handler for automatic issue fetching and assignment.
"""
import os
import hmac
import hashlib
import logging
from typing import Dict, Optional
from fastapi import Request, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime

from app.models import Issue, Developer
from app.github_service import GitHubService
from app.assignment_engine import AssignmentEngine
from app.integrations.notification_service import NotificationService

logger = logging.getLogger(__name__)


class GitHubWebhookHandler:
    """
    Handles GitHub webhook events for automatic issue management.
    
    Supported events:
    - issues.opened: New issue created → Auto-fetch and assign
    - issues.closed: Issue closed → Update status
    - issues.reopened: Issue reopened → Reassign if needed
    - issues.assigned: Manual assignment on GitHub → Sync to database
    - issue_comment.created: New comment → Update priority score
    """
    
    def __init__(self):
        self.github_service = GitHubService()
        self.assignment_engine = AssignmentEngine()
        self.notification_service = NotificationService()
        self.webhook_secret = os.getenv("GITHUB_WEBHOOK_SECRET", "")
        self.auto_assign_enabled = os.getenv("AUTO_ASSIGN_ON_WEBHOOK", "true").lower() == "true"
    
    def verify_signature(self, payload_body: bytes, signature_header: str) -> bool:
        """
        Verify GitHub webhook signature for security.
        
        Args:
            payload_body: Raw request body
            signature_header: X-Hub-Signature-256 header value
            
        Returns:
            True if signature is valid, False otherwise
        """
        if not self.webhook_secret:
            logger.warning("Webhook secret not configured, skipping signature verification")
            return True  # Allow if no secret configured (for development)
        
        if not signature_header:
            return False
        
        # GitHub sends signature as: sha256=<hash>
        hash_object = hmac.new(
            self.webhook_secret.encode('utf-8'),
            msg=payload_body,
            digestmod=hashlib.sha256
        )
        expected_signature = "sha256=" + hash_object.hexdigest()
        
        return hmac.compare_digest(expected_signature, signature_header)
    
    async def handle_issue_opened(
        self,
        db: Session,
        payload: Dict
    ) -> Dict:
        """
        Handle new issue created event.
        
        Args:
            db: Database session
            payload: GitHub webhook payload
            
        Returns:
            Result dictionary
        """
        issue_data = payload.get("issue", {})
        repository = payload.get("repository", {})
        
        if not issue_data:
            return {"status": "error", "message": "No issue data in payload"}
        
        # Extract issue information
        github_issue_id = issue_data.get("number")
        title = issue_data.get("title", "")
        description = issue_data.get("body", "")
        state = issue_data.get("state", "open")
        url = issue_data.get("html_url", "")
        labels = issue_data.get("labels", [])
        created_at_str = issue_data.get("created_at", "")
        updated_at_str = issue_data.get("updated_at", "")
        comments_count = issue_data.get("comments", 0)
        
        # Parse dates
        try:
            created_at = datetime.fromisoformat(created_at_str.replace("Z", "+00:00")) if created_at_str else datetime.now()
            updated_at = datetime.fromisoformat(updated_at_str.replace("Z", "+00:00")) if updated_at_str else datetime.now()
        except Exception as e:
            logger.warning(f"Failed to parse dates: {e}")
            created_at = updated_at = datetime.now()
        
        # Check if issue already exists
        existing_issue = db.query(Issue).filter(
            Issue.github_issue_id == github_issue_id
        ).first()
        
        if existing_issue:
            logger.info(f"Issue #{github_issue_id} already exists, updating")
            # Update existing issue
            existing_issue.title = title
            existing_issue.description = description
            existing_issue.state = state
            existing_issue.url = url
            existing_issue.labels = [label.get("name") for label in labels] if labels else []
            existing_issue.comments_count = comments_count
            existing_issue.github_updated_at = updated_at
            db.commit()
            issue = existing_issue
        else:
            # Create new issue
            issue = Issue(
                github_issue_id=github_issue_id,
                title=title,
                description=description,
                state=state,
                url=url,
                labels=[label.get("name") for label in labels] if labels else [],
                comments_count=comments_count,
                github_created_at=created_at,
                github_updated_at=updated_at
            )
            db.add(issue)
            db.commit()
            db.refresh(issue)
            logger.info(f"Created new issue #{github_issue_id}: {title}")
        
        # Auto-assign if enabled
        assignment_result = None
        if self.auto_assign_enabled:
            try:
                # Calculate priority score
                priority_score = self.assignment_engine.calculate_priority_score(issue)
                issue.priority_score = priority_score
                db.commit()
                
                # Auto-assign to best developer
                assignment_result = await self.assignment_engine.assign_issue_to_best_developer(
                    db,
                    issue.id,
                    auto_assign_github=True
                )
                
                if assignment_result:
                    logger.info(f"Auto-assigned issue #{github_issue_id} to {assignment_result.get('developer_name')}")
            except Exception as e:
                logger.error(f"Failed to auto-assign issue #{github_issue_id}: {e}")
        
        return {
            "status": "success",
            "issue_id": issue.id,
            "github_issue_id": github_issue_id,
            "assigned": assignment_result is not None,
            "assignment": assignment_result
        }
    
    async def handle_issue_closed(
        self,
        db: Session,
        payload: Dict
    ) -> Dict:
        """Handle issue closed event."""
        issue_data = payload.get("issue", {})
        github_issue_id = issue_data.get("number")
        
        if not github_issue_id:
            return {"status": "error", "message": "No issue number in payload"}
        
        issue = db.query(Issue).filter(
            Issue.github_issue_id == github_issue_id
        ).first()
        
        if issue:
            issue.state = "closed"
            if issue_data.get("closed_at"):
                try:
                    closed_at = datetime.fromisoformat(
                        issue_data.get("closed_at").replace("Z", "+00:00")
                    )
                    issue.github_updated_at = closed_at
                except:
                    pass
            db.commit()
            logger.info(f"Updated issue #{github_issue_id} to closed")
        
        return {"status": "success", "github_issue_id": github_issue_id}
    
    async def handle_issue_reopened(
        self,
        db: Session,
        payload: Dict
    ) -> Dict:
        """Handle issue reopened event."""
        issue_data = payload.get("issue", {})
        github_issue_id = issue_data.get("number")
        
        issue = db.query(Issue).filter(
            Issue.github_issue_id == github_issue_id
        ).first()
        
        if issue:
            issue.state = "open"
            db.commit()
            
            # Optionally reassign if no current assignment
            # This could trigger a reassignment logic
            
        return {"status": "success", "github_issue_id": github_issue_id}
    
    async def handle_pr_opened(
        self,
        db: Session,
        payload: Dict
    ) -> Dict:
        """
        Handle pull_request opened event.
        Delegates to GitHubAutomationService for task automation.
        """
        from app.services.github_automation_service import GitHubAutomationService
        
        automation_service = GitHubAutomationService()
        results = await automation_service.handle_pr_opened(db, payload)
        
        return {
            "status": "success",
            "event": "pull_request.opened",
            "task_transitions": results
        }
    
    async def handle_pr_closed(
        self,
        db: Session,
        payload: Dict
    ) -> Dict:
        """
        Handle pull_request closed event.
        Delegates to GitHubAutomationService for task automation.
        """
        from app.services.github_automation_service import GitHubAutomationService
        
        automation_service = GitHubAutomationService()
        results = await automation_service.handle_pr_closed(db, payload)
        
        return {
            "status": "success",
            "event": "pull_request.closed",
            "task_transitions": results
        }
    
    async def handle_push(
        self,
        db: Session,
        payload: Dict
    ) -> Dict:
        """
        Handle push event.
        Delegates to GitHubAutomationService for task automation.
        """
        from app.services.github_automation_service import GitHubAutomationService
        
        automation_service = GitHubAutomationService()
        results = await automation_service.handle_push(db, payload)
        
        return {
            "status": "success",
            "event": "push",
            "task_transitions": results
        }
    
    async def handle_webhook(
        self,
        request: Request,
        db: Session
    ) -> Dict:
        """
        Main webhook handler that routes events to appropriate handlers.
        
        Args:
            request: FastAPI request object
            db: Database session
            
        Returns:
            Result dictionary
        """
        # Get event type
        event_type = request.headers.get("X-GitHub-Event", "")
        
        if not event_type:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing X-GitHub-Event header"
            )
        
        # Get payload
        payload = await request.json()
        action = payload.get("action", "")
        
        # Verify signature
        signature = request.headers.get("X-Hub-Signature-256", "")
        body = await request.body()
        
        if not self.verify_signature(body, signature):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid webhook signature"
            )
        
        # Route to appropriate handler
        if event_type == "issues":
            if action == "opened":
                return await self.handle_issue_opened(db, payload)
            elif action == "closed":
                return await self.handle_issue_closed(db, payload)
            elif action == "reopened":
                return await self.handle_issue_reopened(db, payload)
            else:
                return {"status": "ignored", "action": action}
        
        elif event_type == "pull_request":
            if action == "opened":
                return await self.handle_pr_opened(db, payload)
            elif action == "closed":
                return await self.handle_pr_closed(db, payload)
            elif action == "synchronize":
                # Treat synchronize (new commits on PR) like opened
                return await self.handle_pr_opened(db, payload)
            elif action == "edited":
                # PR title/body edited, extract task key again
                return await self.handle_pr_opened(db, payload)
            else:
                return {"status": "ignored", "action": action}
        
        elif event_type == "push":
            return await self.handle_push(db, payload)
        
        else:
            return {"status": "ignored", "event_type": event_type}
