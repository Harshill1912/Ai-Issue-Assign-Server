"""
SQLAlchemy models for database tables.
Defines the schema for issues, developers, and assignments.
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Enum as SQLEnum, Float, Index, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
import enum


class Skillset(str, enum.Enum):
    """Enumeration for developer skillsets."""
    FRONTEND = "frontend"
    BACKEND = "backend"
    DATABASE = "database"
    DEVOPS = "devops"
    AI = "ai"


class Developer(Base):
    """
    Developer model storing developer information and skillsets.
    """
    __tablename__ = "developers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    github_username = Column(String(100), unique=True, nullable=False, index=True)
    skillset = Column(SQLEnum(Skillset), nullable=False)
    experience_level = Column(String(20), default="mid")  # junior, mid, senior, lead
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationship to assignments
    assignments = relationship("IssueAssignment", back_populates="developer")


class Issue(Base):
    """
    GitHub issue model storing fetched issue data.
    Enhanced with priority scoring and labels.
    """
    __tablename__ = "issues"
    
    # Add composite indexes for common query patterns
    __table_args__ = (
        Index('idx_issue_state_created', 'state', 'created_at'),
        Index('idx_issue_priority_state', 'priority_score', 'state'),
    )

    id = Column(Integer, primary_key=True, index=True)
    github_issue_id = Column(Integer, unique=True, nullable=False, index=True)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    state = Column(String(20), nullable=False)  # open, closed
    url = Column(String(500), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False)
    updated_at = Column(DateTime(timezone=True), nullable=False)
    github_created_at = Column(DateTime(timezone=True), nullable=False)
    github_updated_at = Column(DateTime(timezone=True), nullable=False)
    stored_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Enhanced fields for priority and labels
    priority_score = Column(Integer, default=0, index=True)  # Higher = more urgent
    labels = Column(JSON, nullable=True)  # Store GitHub labels as JSON
    comments_count = Column(Integer, default=0)  # Number of comments

    # Relationship to assignments
    assignments = relationship("IssueAssignment", back_populates="issue")


class IssueAssignment(Base):
    """
    Assignment model linking issues to developers.
    Tracks which developer was assigned to which issue.
    """
    __tablename__ = "issue_assignments"

    id = Column(Integer, primary_key=True, index=True)
    issue_id = Column(Integer, ForeignKey("issues.id"), nullable=False)
    developer_id = Column(Integer, ForeignKey("developers.id"), nullable=False)
    assigned_at = Column(DateTime(timezone=True), server_default=func.now())
    github_assigned = Column(String(10), default="no")  # yes/no

    # Relationships
    issue = relationship("Issue", back_populates="assignments")
    developer = relationship("Developer", back_populates="assignments")


class HistoricalIssue(Base):
    """
    Historical issues with solutions for AI recommendation.
    Stores resolved issues and their solutions for similarity matching.
    """
    __tablename__ = "historical_issues"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    solution = Column(Text, nullable=False)  # The solution that worked
    skillset_required = Column(SQLEnum(Skillset), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class DeveloperPerformance(Base):
    """
    Developer performance tracking model.
    Tracks metrics like resolution time, success rate, workload, etc.
    
    Why track performance:
    - Identify top performers
    - Balance workload
    - Improve assignment decisions
    - Measure team productivity
    """
    __tablename__ = "developer_performance"

    id = Column(Integer, primary_key=True, index=True)
    developer_id = Column(Integer, ForeignKey("developers.id"), unique=True, nullable=False)
    
    # Performance metrics
    total_issues_assigned = Column(Integer, default=0)
    issues_resolved = Column(Integer, default=0)
    issues_open = Column(Integer, default=0)
    average_resolution_time_hours = Column(Float, default=0.0)
    success_rate = Column(Float, default=0.0)  # Percentage (0-100)
    current_workload = Column(Integer, default=0)  # Number of open assigned issues
    
    # Timestamps
    last_updated = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationship
    developer = relationship("Developer", backref="performance")


# ============================================================================
# Task Management Models (Linear-like Task Platform)
# ============================================================================

class TaskStatus(str, enum.Enum):
    """Enumeration for task status states."""
    BACKLOG = "backlog"
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    IN_REVIEW = "in_review"
    DONE = "done"
    CANCELED = "canceled"


class TaskPriority(str, enum.Enum):
    """Enumeration for task priority levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class Task(Base):
    """
    Task model for Linear-like task management.
    Tasks are separate from GitHub issues but can be linked to them.
    """
    __tablename__ = "tasks"
    
    __table_args__ = (
        Index('idx_task_status_updated', 'status', 'updated_at'),
        Index('idx_task_assignee', 'assignee_id'),
        Index('idx_task_github_issue', 'github_issue_id'),
    )

    id = Column(Integer, primary_key=True, index=True)
    task_key = Column(String(20), unique=True, nullable=False, index=True)  # e.g., ENG-123
    
    # Task Content
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    
    # Task Metadata
    status = Column(SQLEnum(TaskStatus), default=TaskStatus.BACKLOG, nullable=False, index=True)
    priority = Column(SQLEnum(TaskPriority), default=TaskPriority.MEDIUM, nullable=False)
    
    # Assignment
    assignee_id = Column(Integer, ForeignKey("developers.id"), nullable=True, index=True)
    reporter_id = Column(Integer, ForeignKey("developers.id"), nullable=False)
    
    # GitHub Linkage
    github_issue_id = Column(Integer, ForeignKey("issues.id"), nullable=True, index=True)
    github_pr_number = Column(Integer, nullable=True)
    github_branch = Column(String(255), nullable=True)
    
    # Task Details
    labels = Column(JSON, nullable=True)  # Tags/labels
    estimate = Column(Integer, nullable=True)  # Estimate in hours
    due_date = Column(DateTime(timezone=True), nullable=True)
    
    # AI Generated Fields
    ai_summary = Column(Text, nullable=True)
    ai_priority_reason = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    assignee = relationship("Developer", foreign_keys=[assignee_id], backref="assigned_tasks")
    reporter = relationship("Developer", foreign_keys=[reporter_id], backref="reported_tasks")
    github_issue = relationship("Issue")
    activities = relationship("TaskActivity", back_populates="task", cascade="all, delete-orphan")
    pr_links = relationship("PullRequestLink", back_populates="task", cascade="all, delete-orphan")
    comments = relationship("TaskComment", back_populates="task", cascade="all, delete-orphan")


class TaskActivity(Base):
    """
    Audit trail for task changes.
    Tracks all events: status changes, assignments, comments, PR links, etc.
    """
    __tablename__ = "task_activities"
    
    __table_args__ = (
        Index('idx_activity_task_created', 'task_id', 'created_at'),
        Index('idx_activity_event_type', 'event_type'),
    )

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False, index=True)
    
    # Event Information
    event_type = Column(String(50), nullable=False)  # created, status_changed, assigned, etc
    old_value = Column(String(255), nullable=True)
    new_value = Column(String(255), nullable=True)
    
    # Who/When
    created_by_id = Column(Integer, ForeignKey("developers.id"), nullable=True)  # null = system
    description = Column(Text, nullable=True)
    context = Column(JSON, nullable=True)  # Extra context (PR number, branch, etc) - renamed from metadata
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    
    # Relationships
    task = relationship("Task", back_populates="activities")
    created_by = relationship("Developer")


class PullRequestLink(Base):
    """
    Links tasks to GitHub pull requests.
    Allows tracking PR status and automating task transitions.
    """
    __tablename__ = "pull_request_links"
    
    __table_args__ = (
        Index('idx_pr_link_task', 'task_id'),
    )

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False, index=True)
    
    # PR Information
    pr_number = Column(Integer, nullable=False)
    branch_name = Column(String(255), nullable=True)
    pr_status = Column(String(20), nullable=False, default="open")  # open, merged, closed
    
    # Timestamps
    linked_at = Column(DateTime(timezone=True), server_default=func.now())
    last_synced = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    task = relationship("Task", back_populates="pr_links")


class TaskComment(Base):
    """
    Comments on tasks for collaboration.
    """
    __tablename__ = "task_comments"
    
    __table_args__ = (
        Index('idx_comment_task', 'task_id'),
    )

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False, index=True)
    author_id = Column(Integer, ForeignKey("developers.id"), nullable=False)
    
    # Comment Content
    content = Column(Text, nullable=False)
    edited = Column(Integer, default=0)  # Count of edits (0 = never edited)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    task = relationship("Task", back_populates="comments")
    author = relationship("Developer")


class WorkflowSettings(Base):
    """
    Global workflow automation settings.
    Controls behavior of task automation (PR -> status transitions, etc).
    """
    __tablename__ = "workflow_settings"

    id = Column(Integer, primary_key=True, index=True)
    
    # Automation Flags
    auto_move_on_branch = Column(Integer, default=1)  # bool: move to in_progress on branch
    auto_move_on_pr_opened = Column(Integer, default=1)  # bool: move to in_review
    auto_move_on_pr_merged = Column(Integer, default=1)  # bool: move to done
    auto_move_on_pr_closed = Column(Integer, default=0)  # bool: move back to in_progress
    
    # Configuration
    task_key_prefix = Column(String(10), default="ENG")
    next_task_number = Column(Integer, default=1)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
