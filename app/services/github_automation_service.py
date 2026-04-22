"""
GitHub automation service for task management.
Handles PR and push events to automatically transition task statuses.
"""
import logging
from typing import Dict, List, Optional
from sqlalchemy.orm import Session
from app.services.task_service import TaskService
from app.services.task_reference_parser import TaskReferenceParser
from app.models import WorkflowSettings, TaskStatus
from app.integrations.notification_service import NotificationService

logger = logging.getLogger(__name__)


class GitHubAutomationService:
    """
    Automates task transitions based on GitHub events (PR opened, merged, push, etc).
    """

    def __init__(self):
        """Initialize automation service."""
        self.task_service = TaskService()
        self.parser = TaskReferenceParser()
        self.notification_service = NotificationService()
        self._settings_cache = None

    def get_workflow_settings(self, db: Session) -> WorkflowSettings:
        """Get workflow settings from database (with caching)."""
        if self._settings_cache:
            return self._settings_cache
        
        settings = db.query(WorkflowSettings).first()
        if not settings:
            # Create default settings
            settings = WorkflowSettings()
            db.add(settings)
            db.commit()
        
        self._settings_cache = settings
        return settings

    async def handle_pr_opened(
        self,
        db: Session,
        pr_payload: Dict
    ) -> List[Dict]:
        """
        Handle pull_request.opened event.
        Extracts task key, links PR to task, moves task to in_review.
        """
        try:
            pr = pr_payload.get('pull_request', {})
            pr_number = pr.get('number')
            pr_title = pr.get('title', '')
            pr_body = pr.get('body', '')
            branch = pr.get('head', {}).get('ref', '')
            
            if not pr_number:
                logger.warning("No PR number in payload")
                return []
            
            # Extract task key
            task_key = self.parser.parse_pr_title(pr_title)
            if not task_key:
                task_key = self.parser.parse_pr_body(pr_body)
                if isinstance(task_key, list) and task_key:
                    task_key = task_key[0]
            if not task_key:
                task_key = self.parser.parse_branch_name(branch)
            
            if not task_key:
                logger.info(f"No task key found in PR #{pr_number}")
                return []
            
            # Find task
            task = self.task_service.get_task_by_key(db, task_key)
            if not task:
                logger.warning(f"Task {task_key} not found")
                return []
            
            # Link PR
            self.task_service.link_github_pr(db, task.id, pr_number, branch)
            logger.info(f"Linked PR #{pr_number} to task {task_key}")
            
            # Auto-move to in_review if enabled
            settings = self.get_workflow_settings(db)
            results = []
            
            if settings.auto_move_on_pr_opened:
                old_status = task.status.value
                self.task_service.change_status(
                    db,
                    task.id,
                    TaskStatus.IN_REVIEW.value
                )
                results.append({
                    "task_key": task_key,
                    "action": "status_changed",
                    "old_status": old_status,
                    "new_status": TaskStatus.IN_REVIEW.value
                })
                
                # Notify
                try:
                    await self.notification_service.notify_task_in_review(db, task, pr)
                except Exception as e:
                    logger.error(f"Error sending notification: {e}")
            
            return results
        
        except Exception as e:
            logger.error(f"Error handling PR opened: {e}", exc_info=True)
            return []

    async def handle_pr_merged(
        self,
        db: Session,
        pr_payload: Dict
    ) -> List[Dict]:
        """
        Handle pull_request.closed with merged=true.
        Moves linked task to done and sets completed_at.
        """
        try:
            pr = pr_payload.get('pull_request', {})
            pr_number = pr.get('number')
            merged = pr.get('merged', False)
            
            if not merged:
                logger.info(f"PR #{pr_number} closed but not merged, skipping")
                return []
            
            # Find tasks linked to this PR
            tasks = self.task_service.find_tasks_by_pr(db, pr_number)
            
            results = []
            for task in tasks:
                old_status = task.status.value
                self.task_service.change_status(
                    db,
                    task.id,
                    TaskStatus.DONE.value
                )
                
                results.append({
                    "task_key": task.task_key,
                    "action": "status_changed",
                    "old_status": old_status,
                    "new_status": TaskStatus.DONE.value
                })
                
                # Notify
                try:
                    await self.notification_service.notify_task_completed(db, task)
                except Exception as e:
                    logger.error(f"Error sending notification: {e}")
                
                logger.info(f"Task {task.task_key}: moved to done (PR #{pr_number} merged)")
            
            return results
        
        except Exception as e:
            logger.error(f"Error handling PR merged: {e}", exc_info=True)
            return []

    async def handle_pr_closed(
        self,
        db: Session,
        pr_payload: Dict
    ) -> List[Dict]:
        """
        Handle pull_request.closed event.
        If merged: move to done.
        If not merged: optionally move back to in_progress.
        """
        try:
            pr = pr_payload.get('pull_request', {})
            merged = pr.get('merged', False)
            
            if merged:
                return await self.handle_pr_merged(db, pr_payload)
            
            # PR closed without merge
            pr_number = pr.get('number')
            tasks = self.task_service.find_tasks_by_pr(db, pr_number)
            
            settings = self.get_workflow_settings(db)
            results = []
            
            if settings.auto_move_on_pr_closed:
                for task in tasks:
                    # Only move back if in in_review
                    if task.status == TaskStatus.IN_REVIEW:
                        self.task_service.change_status(
                            db,
                            task.id,
                            TaskStatus.IN_PROGRESS.value
                        )
                        
                        results.append({
                            "task_key": task.task_key,
                            "action": "status_changed",
                            "old_status": TaskStatus.IN_REVIEW.value,
                            "new_status": TaskStatus.IN_PROGRESS.value
                        })
                        
                        logger.info(f"Task {task.task_key}: moved back to in_progress (PR #{pr_number} closed)")
            
            return results
        
        except Exception as e:
            logger.error(f"Error handling PR closed: {e}", exc_info=True)
            return []

    async def handle_push(
        self,
        db: Session,
        push_payload: Dict
    ) -> List[Dict]:
        """
        Handle push event.
        Extracts task keys from branch and commits.
        Moves backlog/todo tasks to in_progress.
        """
        try:
            # Extract task keys
            task_keys = self.parser.parse_github_payload_push(push_payload)
            
            if not task_keys:
                logger.info("No task keys found in push event")
                return []
            
            settings = self.get_workflow_settings(db)
            results = []
            
            if not settings.auto_move_on_branch:
                logger.info("Auto move on branch disabled")
                return []
            
            # Move tasks to in_progress
            for task_key in task_keys:
                task = self.task_service.get_task_by_key(db, task_key)
                if not task:
                    logger.warning(f"Task {task_key} not found")
                    continue
                
                # Only move if in backlog or todo
                if task.status in [TaskStatus.BACKLOG, TaskStatus.TODO]:
                    old_status = task.status.value
                    self.task_service.change_status(
                        db,
                        task.id,
                        TaskStatus.IN_PROGRESS.value
                    )
                    
                    results.append({
                        "task_key": task_key,
                        "action": "status_changed",
                        "old_status": old_status,
                        "new_status": TaskStatus.IN_PROGRESS.value
                    })
                    
                    logger.info(f"Task {task_key}: moved to in_progress (push detected)")
            
            return results
        
        except Exception as e:
            logger.error(f"Error handling push: {e}", exc_info=True)
            return []

    async def sync_pr_status(
        self,
        db: Session,
        task_id: int
    ) -> Optional[Dict]:
        """
        Sync PR status from GitHub API.
        Updates PullRequestLink record.
        
        Note: This would require GitHub API call.
        For now, returns current link status.
        """
        task = self.task_service.get_task_by_id(db, task_id)
        if not task or not task.pr_links:
            return None
        
        # In a full implementation, would call GitHub API here
        # For now, just return current status
        pr_link = task.pr_links[0]
        return {
            "pr_number": pr_link.pr_number,
            "pr_status": pr_link.pr_status,
            "last_synced": pr_link.last_synced
        }
