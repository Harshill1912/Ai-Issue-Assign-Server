"""
Task management service for Linear-like task platform.
Handles all task CRUD operations, status transitions, and automation.
"""
import logging
from typing import Optional, List, Dict
from sqlalchemy.orm import Session
from sqlalchemy import and_, func
from datetime import datetime, timezone as dt_timezone
from app.models import (
    Task, TaskActivity, TaskComment, PullRequestLink, WorkflowSettings,
    TaskStatus, TaskPriority, Developer
)

logger = logging.getLogger(__name__)


class TaskService:
    """
    Service for managing tasks with full CRUD, transitions, and activity logging.
    """

    def __init__(self):
        """Initialize task service."""
        self.logger = logger

    def _get_next_task_key(self, db: Session, prefix: str = "ENG") -> str:
        """Generate next task key."""
        settings = db.query(WorkflowSettings).first()
        if not settings:
            settings = WorkflowSettings(task_key_prefix=prefix)
            db.add(settings)
            db.commit()
        
        task_key = f"{settings.task_key_prefix}-{settings.next_task_number}"
        settings.next_task_number += 1
        db.commit()
        return task_key

    def create_task(
        self,
        db: Session,
        title: str,
        description: Optional[str] = None,
        priority: str = "medium",
        assignee_id: Optional[int] = None,
        reporter_id: Optional[int] = None,
        due_date: Optional[datetime] = None,
        estimate: Optional[int] = None,
        **kwargs
    ) -> Task:
        """Create a new task with auto-generated task key."""
        task_key = self._get_next_task_key(db)
        
        task = Task(
            task_key=task_key,
            title=title,
            description=description,
            priority=TaskPriority(priority),
            status=TaskStatus.BACKLOG,
            assignee_id=assignee_id,
            reporter_id=reporter_id,
            due_date=due_date,
            estimate=estimate
        )
        
        db.add(task)
        db.commit()
        db.refresh(task)
        
        # Log creation activity
        self.record_activity(
            db,
            task.id,
            event_type="created",
            description=f"Task created: {title}",
            created_by_id=reporter_id
        )
        
        self.logger.info(f"Created task {task.task_key}: {title}")
        return task

    def get_task_by_id(self, db: Session, task_id: int) -> Optional[Task]:
        """Get task by ID."""
        return db.query(Task).filter(Task.id == task_id).first()

    def get_task_by_key(self, db: Session, task_key: str) -> Optional[Task]:
        """Get task by task key (e.g., ENG-123)."""
        return db.query(Task).filter(Task.task_key == task_key).first()

    def update_task(
        self,
        db: Session,
        task_id: int,
        **update_fields
    ) -> Optional[Task]:
        """Update task fields (does not create activity)."""
        task = self.get_task_by_id(db, task_id)
        if not task:
            return None
        
        for field, value in update_fields.items():
            if hasattr(task, field) and value is not None:
                setattr(task, field, value)
        
        db.commit()
        db.refresh(task)
        return task

    def list_tasks(
        self,
        db: Session,
        status: Optional[str] = None,
        assignee_id: Optional[int] = None,
        priority: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[Task]:
        """List tasks with filters."""
        query = db.query(Task)
        
        if status:
            try:
                query = query.filter(Task.status == TaskStatus(status))
            except ValueError:
                pass
        
        if assignee_id:
            query = query.filter(Task.assignee_id == assignee_id)
        
        if priority:
            try:
                query = query.filter(Task.priority == TaskPriority(priority))
            except ValueError:
                pass
        
        if search:
            search_term = f"%{search}%"
            query = query.filter(
                (Task.title.ilike(search_term)) |
                (Task.description.ilike(search_term)) |
                (Task.task_key.ilike(search_term))
            )
        
        return query.order_by(Task.updated_at.desc()).offset(offset).limit(limit).all()

    def change_status(
        self,
        db: Session,
        task_id: int,
        new_status: str,
        actor_id: Optional[int] = None
    ) -> Optional[Task]:
        """Change task status and record activity."""
        task = self.get_task_by_id(db, task_id)
        if not task:
            return None
        
        old_status = task.status.value
        
        try:
            task.status = TaskStatus(new_status)
        except ValueError:
            self.logger.error(f"Invalid status: {new_status}")
            return None
        
        # Set completed_at if moving to done
        if new_status == "done":
            task.completed_at = datetime.now(dt_timezone.utc)
        elif old_status == "done" and new_status != "done":
            # Reopening a task
            task.completed_at = None
        
        db.commit()
        db.refresh(task)
        
        # Log activity
        self.record_activity(
            db,
            task.id,
            event_type="status_changed",
            old_value=old_status,
            new_value=new_status,
            description=f"Status changed from {old_status} to {new_status}",
            created_by_id=actor_id,
            context={"old_status": old_status, "new_status": new_status}
        )
        
        self.logger.info(f"Task {task.task_key}: {old_status} → {new_status}")
        return task

    def assign_task(
        self,
        db: Session,
        task_id: int,
        developer_id: int,
        actor_id: Optional[int] = None
    ) -> Optional[Task]:
        """Assign task to developer and record activity."""
        task = self.get_task_by_id(db, task_id)
        if not task:
            return None
        
        old_assignee = task.assignee_id
        task.assignee_id = developer_id
        db.commit()
        db.refresh(task)
        
        # Get developer names for logging
        old_dev_name = "unassigned"
        if old_assignee:
            old_dev = db.query(Developer).filter(Developer.id == old_assignee).first()
            if old_dev:
                old_dev_name = old_dev.name
        
        new_dev = db.query(Developer).filter(Developer.id == developer_id).first()
        new_dev_name = new_dev.name if new_dev else "unknown"
        
        # Log activity
        self.record_activity(
            db,
            task.id,
            event_type="assigned",
            old_value=old_dev_name,
            new_value=new_dev_name,
            description=f"Assigned to {new_dev_name}",
            created_by_id=actor_id
        )
        
        self.logger.info(f"Task {task.task_key}: assigned to {new_dev_name}")
        return task

    def record_activity(
        self,
        db: Session,
        task_id: int,
        event_type: str,
        old_value: Optional[str] = None,
        new_value: Optional[str] = None,
        description: Optional[str] = None,
        created_by_id: Optional[int] = None,
        context: Optional[Dict] = None
    ) -> TaskActivity:
        """Record activity for audit trail."""
        activity = TaskActivity(
            task_id=task_id,
            event_type=event_type,
            old_value=old_value,
            new_value=new_value,
            created_by_id=created_by_id,
            description=description,
            context=context
        )
        db.add(activity)
        db.commit()
        return activity

    def get_activity_log(
        self,
        db: Session,
        task_id: int,
        limit: int = 50
    ) -> List[TaskActivity]:
        """Get activity log for task."""
        return db.query(TaskActivity).filter(
            TaskActivity.task_id == task_id
        ).order_by(TaskActivity.created_at.desc()).limit(limit).all()

    def add_comment(
        self,
        db: Session,
        task_id: int,
        content: str,
        author_id: int
    ) -> Optional[TaskComment]:
        """Add comment to task."""
        task = self.get_task_by_id(db, task_id)
        if not task:
            return None
        
        comment = TaskComment(
            task_id=task_id,
            author_id=author_id,
            content=content
        )
        db.add(comment)
        db.commit()
        db.refresh(comment)
        
        # Log activity
        self.record_activity(
            db,
            task_id,
            event_type="commented",
            description=f"Comment added: {content[:100]}...",
            created_by_id=author_id
        )
        
        return comment

    def link_github_issue(
        self,
        db: Session,
        task_id: int,
        github_issue_id: int
    ) -> Optional[Task]:
        """Link GitHub issue to task."""
        task = self.get_task_by_id(db, task_id)
        if not task:
            return None
        
        task.github_issue_id = github_issue_id
        db.commit()
        db.refresh(task)
        
        self.record_activity(
            db,
            task_id,
            event_type="linked_issue",
            description=f"Linked to GitHub issue #{github_issue_id}"
        )
        
        return task

    def link_github_pr(
        self,
        db: Session,
        task_id: int,
        pr_number: int,
        branch_name: Optional[str] = None
    ) -> PullRequestLink:
        """Link GitHub PR to task."""
        task = self.get_task_by_id(db, task_id)
        if task:
            task.github_pr_number = pr_number
            if branch_name:
                task.github_branch = branch_name
            db.commit()
        
        # Check if link already exists
        existing = db.query(PullRequestLink).filter(
            and_(
                PullRequestLink.task_id == task_id,
                PullRequestLink.pr_number == pr_number
            )
        ).first()
        
        if existing:
            return existing
        
        pr_link = PullRequestLink(
            task_id=task_id,
            pr_number=pr_number,
            branch_name=branch_name,
            pr_status="open"
        )
        db.add(pr_link)
        db.commit()
        db.refresh(pr_link)
        
        self.record_activity(
            db,
            task_id,
            event_type="linked_pr",
            description=f"Linked to GitHub PR #{pr_number}",
            context={"pr_number": pr_number, "branch": branch_name}
        )
        
        return pr_link

    def find_task_by_github_issue(
        self,
        db: Session,
        github_issue_id: int
    ) -> Optional[Task]:
        """Find task by GitHub issue ID."""
        return db.query(Task).filter(Task.github_issue_id == github_issue_id).first()

    def find_tasks_by_pr(
        self,
        db: Session,
        pr_number: int
    ) -> List[Task]:
        """Find tasks linked to a PR number."""
        pr_links = db.query(PullRequestLink).filter(
            PullRequestLink.pr_number == pr_number
        ).all()
        
        task_ids = [link.task_id for link in pr_links]
        if not task_ids:
            return []
        
        return db.query(Task).filter(Task.id.in_(task_ids)).all()

    def get_dashboard_summary(self, db: Session) -> Dict:
        """Get dashboard summary with status counts and recent tasks."""
        status_counts = {}
        for status in TaskStatus:
            count = db.query(Task).filter(Task.status == status).count()
            status_counts[status.value] = count
        
        recent_tasks = db.query(Task).order_by(
            Task.updated_at.desc()
        ).limit(5).all()
        
        in_review_tasks = db.query(Task).filter(
            Task.status == TaskStatus.IN_REVIEW
        ).order_by(Task.updated_at.desc()).limit(5).all()
        
        completed_this_week = db.query(Task).filter(
            and_(
                Task.status == TaskStatus.DONE,
                Task.completed_at >= func.now() - func.interval('7 days')
            )
        ).count()
        
        overdue_tasks = db.query(Task).filter(
            and_(
                Task.due_date.isnot(None),
                Task.due_date < func.now(),
                Task.status != TaskStatus.DONE
            )
        ).all()
        
        return {
            "status_counts": status_counts,
            "recent_tasks": recent_tasks,
            "in_review_tasks": in_review_tasks,
            "completed_this_week": completed_this_week,
            "overdue_tasks": overdue_tasks
        }

    def search_tasks(
        self,
        db: Session,
        query: str,
        limit: int = 20
    ) -> List[Task]:
        """Full-text search tasks."""
        search_term = f"%{query}%"
        return db.query(Task).filter(
            (Task.title.ilike(search_term)) |
            (Task.description.ilike(search_term)) |
            (Task.task_key.ilike(search_term))
        ).order_by(Task.updated_at.desc()).limit(limit).all()

    def get_tasks_for_assignee(
        self,
        db: Session,
        assignee_id: int
    ) -> List[Task]:
        """Get all tasks assigned to developer."""
        return db.query(Task).filter(
            Task.assignee_id == assignee_id
        ).order_by(Task.updated_at.desc()).all()

    def get_overdue_tasks(self, db: Session) -> List[Task]:
        """Get overdue tasks."""
        return db.query(Task).filter(
            and_(
                Task.due_date.isnot(None),
                Task.due_date < func.now(),
                Task.status != TaskStatus.DONE
            )
        ).order_by(Task.due_date.asc()).all()

    def delete_task(self, db: Session, task_id: int) -> bool:
        """Soft delete task by setting status to canceled."""
        task = self.get_task_by_id(db, task_id)
        if not task:
            return False
        
        self.change_status(db, task_id, "canceled")
        return True
