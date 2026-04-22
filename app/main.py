"""
FastAPI main application file.
Defines all API endpoints and request/response models.
"""
from fastapi import FastAPI, Depends, HTTPException, status, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime
import logging

from app.database import get_db, Base, engine
from app.models import (
    Developer, Issue, IssueAssignment, Skillset, HistoricalIssue, DeveloperPerformance,
    Task, TaskActivity, PullRequestLink, TaskStatus, TaskPriority, WorkflowSettings
)
from app.github_service import GitHubService
from app.assignment_engine import AssignmentEngine
from app.ai_recommender import AIRecommender
from app.services.ai_analysis_service import AIAnalysisService
from app.services.task_service import TaskService
from app.analytics import AssignmentAnalytics, PerformanceTracker
from app.cache import cache_manager, cache_result
from app.integrations.notification_service import NotificationService
from app.webhooks.github_webhook import GitHubWebhookHandler

# Create database tables
Base.metadata.create_all(bind=engine)

# Initialize FastAPI app
app = FastAPI(
    title="AI Issue Assignment Assistant with Task Management",
    description="Production-grade backend for automatic GitHub issue assignment, solution suggestions, and task management",
    version="2.0.0"
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# CORS middleware for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize services
github_service = GitHubService()
assignment_engine = AssignmentEngine()
ai_recommender = AIRecommender()  # Legacy, kept for backward compatibility
ai_analysis_service = AIAnalysisService()  # New optimized service
task_service = TaskService()
webhook_handler = GitHubWebhookHandler()
analytics = AssignmentAnalytics()
performance_tracker = PerformanceTracker()
notification_service = NotificationService()


# Pydantic models for request/response
class DeveloperCreate(BaseModel):
    name: str
    github_username: str
    skillset: Skillset
    experience_level: Optional[str] = "mid"  # junior, mid, senior, lead


class DeveloperResponse(BaseModel):
    id: int
    name: str
    github_username: str
    skillset: str
    experience_level: Optional[str] = "mid"

    class Config:
        from_attributes = True


class IssueResponse(BaseModel):
    id: int
    github_issue_id: int
    title: str
    description: Optional[str]
    state: str
    url: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AssignmentResponse(BaseModel):
    id: int
    issue_id: int
    developer_id: int
    assigned_at: datetime
    github_assigned: str

    class Config:
        from_attributes = True


class SolutionSuggestionResponse(BaseModel):
    issue_id: int
    issue_title: str
    suggestions: List[dict]
    message: str


class AssignmentDetailResponse(BaseModel):
    """Response model for assignment details."""
    assignment_id: int
    issue_id: int
    issue_number: int
    issue_title: str
    issue_url: str
    issue_priority_score: int
    issue_state: str
    developer_id: int
    developer_name: str
    developer_username: str
    developer_skillset: str
    assigned_at: datetime
    github_assigned: str

    class Config:
        from_attributes = True


# API Endpoints

@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "message": "AI Issue Assignment Assistant with Task Management",
        "version": "2.0.0",
        "endpoints": {
            "issues": {
                "POST /fetch-issues": "Fetch issues from GitHub",
                "POST /assign-issues": "Run assignment engine",
                "GET /issues": "List stored issues",
                "GET /suggest-solution/{issue_id}": "Get solution suggestion"
            },
            "tasks": {
                "POST /tasks": "Create task",
                "GET /tasks": "List tasks with filters",
                "GET /tasks/{task_id}": "Get task detail",
                "GET /tasks/key/{task_key}": "Get task by key (ENG-123)",
                "PUT /tasks/{task_id}": "Update task",
                "DELETE /tasks/{task_id}": "Delete task",
                "POST /tasks/{task_id}/change-status": "Change task status",
                "POST /tasks/{task_id}/assign": "Assign task to developer",
                "GET /tasks/{task_id}/activity": "Get task activity log",
                "POST /tasks/search": "Search tasks",
                "GET /dashboard/summary": "Dashboard summary",
                "GET /workflow-settings": "Get workflow settings",
                "POST /workflow-settings": "Update workflow settings"
            },
            "developers": {
                "POST /developers": "Create developer",
                "GET /developers": "List developers"
            },
            "webhooks": {
                "POST /webhooks/github": "GitHub webhook (issues, PRs, pushes)"
            }
        }
    }


@app.post("/fetch-issues", status_code=status.HTTP_200_OK)
async def fetch_issues(
    state: str = "open",
    auto_assign: bool = True,
    auto_assign_github: bool = True,  # Changed default to True for automation
    use_workload_balancing: bool = True,
    use_priority: bool = True,
    db: Session = Depends(get_db)
):
    """
    Fetch issues from GitHub repository and store them in database.
    Automatically assigns issues to developers after fetching (if auto_assign is True).
    
    Args:
        state: Issue state to fetch (open, closed, all). Defaults to "open".
        auto_assign: If True, automatically assign fetched issues to developers. Defaults to True.
        auto_assign_github: If True, also assign on GitHub. Defaults to True.
        use_workload_balancing: If True, consider developer workload. Defaults to True.
        use_priority: If True, assign by priority score. Defaults to True.
        db: Database session
        
    Returns:
        Number of issues fetched, stored, and assigned
    """
    try:
        # Fetch issues from GitHub
        issues = await github_service.fetch_issues(state=state)
        
        # Store issues in database
        stored_count = github_service.store_issues(db, issues)
        
        assigned_count = 0
        github_assigned_count = 0
        
        # Automatically assign issues if enabled
        if auto_assign and stored_count > 0:
            # Get all newly stored open issues without assignments
            from sqlalchemy import and_
            
            open_issues = db.query(Issue).outerjoin(
                IssueAssignment,
                and_(
                    IssueAssignment.issue_id == Issue.id
                )
            ).filter(
                Issue.state == "open",
                IssueAssignment.id.is_(None)  # No assignment exists
            ).all()
            
            if open_issues:
                # Use priority-based assignment if enabled
                if use_priority:
                    assignments = assignment_engine.assign_issues_by_priority(
                        db,
                        open_issues,
                        use_workload_balancing=use_workload_balancing
                    )
                else:
                    # Process individually
                    assignments = []
                    for issue in open_issues:
                        assignment = assignment_engine.process_issue_assignment(
                            db,
                            issue,
                            use_workload_balancing=use_workload_balancing,
                            auto_assign_github=False  # Handle GitHub assignment separately
                        )
                        if assignment:
                            assignments.append(assignment)
                
                assigned_count = len(assignments)
                
                # Optionally assign on GitHub
                if auto_assign_github:
                    for assignment in assignments:
                        issue = db.query(Issue).filter(Issue.id == assignment.issue_id).first()
                        developer = db.query(Developer).filter(
                            Developer.id == assignment.developer_id
                        ).first()
                        
                        if developer and issue:
                            success = await github_service.assign_developer_to_issue(
                                issue.github_issue_id,
                                developer.github_username
                            )
                            
                            if success:
                                assignment.github_assigned = "yes"
                                db.commit()
                                github_assigned_count += 1
                
                # Update performance metrics after assignment
                if assigned_count > 0:
                    for assignment in assignments:
                        performance_tracker.update_developer_performance(
                            db,
                            assignment.developer_id
                        )
        
        return {
            "message": "Issues fetched and stored successfully",
            "fetched": len(issues),
            "stored": stored_count,
            "assigned_locally": assigned_count if auto_assign else None,
            "assigned_on_github": github_assigned_count if (auto_assign and auto_assign_github) else None,
            "auto_assignment_enabled": auto_assign
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching issues: {str(e)}"
        )


@app.post("/assign-issues", status_code=status.HTTP_200_OK)
async def assign_issues(
    auto_assign_github: bool = True,  # Changed default to True for automation
    use_workload_balancing: bool = True,
    use_priority: bool = True,
    db: Session = Depends(get_db)
):
    """
    Run enhanced assignment engine to assign unassigned open issues to developers.
    
    Enhanced features:
    - Workload balancing (distributes issues evenly)
    - Priority scoring (handles urgent issues first)
    - Performance-based selection
    
    Args:
        auto_assign_github: If True, also assign on GitHub. Defaults to False.
        use_workload_balancing: If True, consider developer workload. Defaults to True.
        use_priority: If True, assign by priority score. Defaults to True.
        db: Database session
        
    Returns:
        Assignment results with detailed statistics
    """
    try:
        # Get all open issues without assignments (optimized query)
        # Use LEFT JOIN to filter out already assigned issues
        from sqlalchemy import and_
        
        open_issues = db.query(Issue).outerjoin(
            IssueAssignment,
            and_(
                IssueAssignment.issue_id == Issue.id
            )
        ).filter(
            Issue.state == "open",
            IssueAssignment.id.is_(None)  # No assignment exists
        ).all()
        
        if not open_issues:
            return {
                "message": "No unassigned open issues found",
                "issues_processed": 0,
                "assigned_locally": 0
            }
        
        assigned_count = 0
        github_assigned_count = 0
        failed_assignments = []
        
        # Use priority-based assignment if enabled
        if use_priority:
            assignments = assignment_engine.assign_issues_by_priority(
                db,
                open_issues,
                use_workload_balancing=use_workload_balancing
            )
        else:
            # Process individually
            assignments = []
            for issue in open_issues:
                assignment = assignment_engine.process_issue_assignment(
                    db,
                    issue,
                    use_workload_balancing=use_workload_balancing,
                    auto_assign_github=False  # Handle GitHub assignment separately
                )
                if assignment:
                    assignments.append(assignment)
        
        assigned_count = len(assignments)
        
        # Optionally assign on GitHub
        if auto_assign_github:
            for assignment in assignments:
                issue = db.query(Issue).filter(Issue.id == assignment.issue_id).first()
                developer = db.query(Developer).filter(
                    Developer.id == assignment.developer_id
                ).first()
                
                if developer and issue:
                    success = await github_service.assign_developer_to_issue(
                        issue.github_issue_id,
                        developer.github_username
                    )
                    
                    if success:
                        assignment.github_assigned = "yes"
                        db.commit()
                        github_assigned_count += 1
                    else:
                        failed_assignments.append({
                            "issue_id": issue.id,
                            "issue_number": issue.github_issue_id,
                            "developer": developer.github_username
                        })
                    
                    # Send notification after assignment
                    try:
                        await notification_service.notify_assignment(
                            db, assignment, issue, developer
                        )
                    except Exception as e:
                        # Don't fail the whole request if notification fails
                        print(f"Notification failed: {e}")
        
        # Update performance metrics after assignment
        if assigned_count > 0:
            for assignment in assignments:
                performance_tracker.update_developer_performance(
                    db,
                    assignment.developer_id
                )
        
        return {
            "message": "Assignment process completed",
            "issues_processed": len(open_issues),
            "assigned_locally": assigned_count,
            "assigned_on_github": github_assigned_count if auto_assign_github else None,
            "failed_github_assignments": failed_assignments if failed_assignments else None,
            "features_used": {
                "workload_balancing": use_workload_balancing,
                "priority_scoring": use_priority
            }
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error assigning issues: {str(e)}"
        )


@app.post("/assign-issue", status_code=status.HTTP_200_OK)
async def assign_single_issue(
    issue_id: int,
    developer_id: int,
    auto_assign_github: bool = False,
    db: Session = Depends(get_db)
):
    """
    Assign a single issue to a specific developer.
    
    Args:
        issue_id: ID of the issue to assign
        developer_id: ID of the developer to assign to
        auto_assign_github: If True, also assign on GitHub. Defaults to False.
        db: Database session
        
    Returns:
        Assignment result
    """
    try:
        # Get issue and developer
        issue = db.query(Issue).filter(Issue.id == issue_id).first()
        developer = db.query(Developer).filter(Developer.id == developer_id).first()
        
        if not issue:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Issue with id {issue_id} not found"
            )
        
        if not developer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Developer with id {developer_id} not found"
            )
        
        # Check if already assigned
        existing = db.query(IssueAssignment).filter(
            IssueAssignment.issue_id == issue_id,
            IssueAssignment.developer_id == developer_id
        ).first()
        
        if existing:
            return {
                "message": "Issue already assigned to this developer",
                "assignment_id": existing.id,
                "issue_id": issue_id,
                "developer_id": developer_id
            }
        
        # Create assignment
        assignment = assignment_engine.assign_issue(db, issue, developer)
        
        github_assigned = False
        if auto_assign_github:
            success = await github_service.assign_developer_to_issue(
                issue.github_issue_id,
                developer.github_username
            )
            if success:
                assignment.github_assigned = "yes"
                db.commit()
                github_assigned = True
        
        # Send notification after assignment
        try:
            await notification_service.notify_assignment(
                db, assignment, issue, developer
            )
        except Exception as e:
            # Don't fail the whole request if notification fails
            print(f"Notification failed: {e}")
        
        # Update performance metrics
        performance_tracker.update_developer_performance(db, developer_id)
        
        return {
            "message": "Issue assigned successfully",
            "assignment_id": assignment.id,
            "issue_id": issue_id,
            "issue_title": issue.title,
            "developer_id": developer_id,
            "developer_name": developer.name,
            "github_assigned": github_assigned
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error assigning issue: {str(e)}"
        )


@app.post("/assign-issue-auto/{issue_id}", status_code=status.HTTP_200_OK)
async def assign_issue_automatically(
    issue_id: int,
    auto_assign_github: bool = True,
    db: Session = Depends(get_db)
):
    """
    Automatically assign a single issue to the best developer.
    Works exactly like a manager would assign it.
    
    Uses intelligent scoring based on:
    - Skill match
    - Current workload
    - Experience level
    - Issue priority
    - Performance metrics
    
    Args:
        issue_id: ID of the issue to assign
        auto_assign_github: If True, also assign on GitHub. Defaults to True.
        db: Database session
        
    Returns:
        Assignment result with developer details
    """
    try:
        result = await assignment_engine.assign_issue_to_best_developer(
            db,
            issue_id,
            auto_assign_github=auto_assign_github
        )
        
        if not result:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Issue {issue_id} not found or no suitable developer available"
            )
        
        return {
            "message": "Issue assigned automatically to best developer",
            **result
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error assigning issue: {str(e)}"
        )


@app.get("/issues", response_model=List[IssueResponse])
@cache_result(prefix="issues_list", expiration=300)  # Cache for 5 minutes
async def get_issues(
    state: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """
    List stored issues with optional filtering.
    
    Optimized with:
    - Database indexes for faster queries
    - Caching to reduce database load
    - Efficient pagination
    
    Args:
        state: Filter by state (open, closed). Optional.
        skip: Number of records to skip (pagination)
        limit: Maximum number of records to return
        db: Database session
        
    Returns:
        List of issues
    """
    # Use indexed query for better performance
    query = db.query(Issue)
    
    if state:
        # Uses composite index (state, created_at)
        query = query.filter(Issue.state == state)
    
    # Order by created_at (indexed) with efficient pagination
    issues = query.order_by(Issue.created_at.desc()).offset(skip).limit(limit).all()
    
    return issues


@app.get("/suggest-solution/{issue_id}", response_model=SolutionSuggestionResponse)
async def suggest_solution(
    issue_id: int,
    db: Session = Depends(get_db)
):
    """
    Get AI-powered solution suggestion for an issue.
    Uses sentence embeddings for semantic similarity matching.
    
    Features:
    - Combines title and description for better matching
    - Uses sentence-transformers (all-MiniLM-L6-v2) for semantic understanding
    - Similarity threshold: 0.30 (only returns relevant matches)
    - Returns top 3 most similar issues
    
    Args:
        issue_id: ID of the issue
        db: Database session
        
    Returns:
        Solution suggestions based on similar historical issues
    """
    try:
        # Get the issue
        issue = db.query(Issue).filter(Issue.id == issue_id).first()
        
        if not issue:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Issue with id {issue_id} not found"
            )
        
        # Get all historical issues
        historical_issues = db.query(HistoricalIssue).all()
        
        if not historical_issues:
            return {
                "issue_id": issue_id,
                "issue_title": issue.title,
                "suggestions": [],
                "message": "No similar issues found"
            }
        
        # Find similar issues using the new optimized service
        similar_issues = ai_analysis_service.find_similar_issues_from_models(
            new_issue=issue,
            historical_issues=historical_issues,
            similarity_threshold=0.30,  # As specified
            top_n=3  # Top 3 results
        )
        
        if not similar_issues:
            return {
                "issue_id": issue_id,
                "issue_title": issue.title,
                "suggestions": [],
                "message": "No similar issues found"
            }
        
        return {
            "issue_id": issue_id,
            "issue_title": issue.title,
            "suggestions": similar_issues,
            "message": f"Found {len(similar_issues)} similar issue(s) with solutions."
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating suggestion: {str(e)}"
        )


# Developer management endpoints

@app.post("/developers", response_model=DeveloperResponse, status_code=status.HTTP_201_CREATED)
async def create_developer(
    developer: DeveloperCreate,
    db: Session = Depends(get_db)
):
    """
    Create a new developer in the database.
    
    Args:
        developer: Developer data
        db: Database session
        
    Returns:
        Created developer
    """
    # Check if developer already exists
    existing = db.query(Developer).filter(
        Developer.github_username == developer.github_username
    ).first()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Developer with username {developer.github_username} already exists"
        )
    
    new_developer = Developer(
        name=developer.name,
        github_username=developer.github_username,
        skillset=developer.skillset,
        experience_level=developer.experience_level or "mid"
    )
    
    db.add(new_developer)
    db.commit()
    db.refresh(new_developer)
    
    return new_developer


@app.get("/developers", response_model=List[DeveloperResponse])
async def get_developers(
    skillset: Optional[Skillset] = None,
    db: Session = Depends(get_db)
):
    """
    List all developers, optionally filtered by skillset.
    
    Args:
        skillset: Filter by skillset. Optional.
        db: Database session
        
    Returns:
        List of developers
    """
    query = db.query(Developer)
    
    if skillset:
        query = query.filter(Developer.skillset == skillset)
    
    developers = query.all()
    return developers


@app.get("/assignments", response_model=List[AssignmentDetailResponse])
@cache_result(prefix="assignments_list", expiration=300)  # Cache for 5 minutes
async def get_assignments(
    developer_id: Optional[int] = None,
    issue_id: Optional[int] = None,
    state: Optional[str] = "open",
    db: Session = Depends(get_db)
):
    """
    View all issue assignments with detailed information.
    
    Shows which issues are assigned to which developers with full details.
    
    Args:
        developer_id: Filter by specific developer. Optional.
        issue_id: Filter by specific issue. Optional.
        state: Filter by issue state (open, closed, all). Defaults to "open".
        db: Database session
        
    Returns:
        List of assignments with issue and developer details
    """
    from sqlalchemy.orm import joinedload
    
    query = db.query(IssueAssignment).join(Issue).join(Developer)
    
    # Filter by issue state
    if state and state != "all":
        query = query.filter(Issue.state == state)
    
    # Filter by developer
    if developer_id:
        query = query.filter(IssueAssignment.developer_id == developer_id)
    
    # Filter by issue
    if issue_id:
        query = query.filter(IssueAssignment.issue_id == issue_id)
    
    assignments = query.order_by(IssueAssignment.assigned_at.desc()).all()
    
    # Format response
    result = []
    for assignment in assignments:
        result.append({
            "assignment_id": assignment.id,
            "issue_id": assignment.issue_id,
            "issue_number": assignment.issue.github_issue_id,
            "issue_title": assignment.issue.title,
            "issue_url": assignment.issue.url,
            "issue_priority_score": assignment.issue.priority_score or 0,
            "issue_state": assignment.issue.state,
            "developer_id": assignment.developer_id,
            "developer_name": assignment.developer.name,
            "developer_username": assignment.developer.github_username,
            "developer_skillset": assignment.developer.skillset.value,
            "assigned_at": assignment.assigned_at,
            "github_assigned": assignment.github_assigned
        })
    
    return result


@app.get("/assignments/search")
@cache_result(prefix="assignments_search", expiration=300)
async def search_assignments_by_developer(
    developer_name: Optional[str] = None,
    developer_username: Optional[str] = None,
    state: Optional[str] = "open",
    db: Session = Depends(get_db)
):
    """
    Search assignments by developer name or username.
    
    Args:
        developer_name: Search by developer name (partial match). Optional.
        developer_username: Search by GitHub username (partial match). Optional.
        state: Filter by issue state (open, closed, all). Defaults to "open".
        db: Database session
        
    Returns:
        List of assignments matching the search criteria
    """
    from sqlalchemy import or_
    
    query = db.query(IssueAssignment).join(Issue).join(Developer)
    
    # Filter by issue state
    if state and state != "all":
        query = query.filter(Issue.state == state)
    
    # Search by developer name or username
    if developer_name:
        query = query.filter(
            Developer.name.ilike(f"%{developer_name}%")
        )
    
    if developer_username:
        query = query.filter(
            Developer.github_username.ilike(f"%{developer_username}%")
        )
    
    assignments = query.order_by(IssueAssignment.assigned_at.desc()).all()
    
    # Format response
    result = []
    for assignment in assignments:
        result.append({
            "assignment_id": assignment.id,
            "issue_id": assignment.issue_id,
            "issue_number": assignment.issue.github_issue_id,
            "issue_title": assignment.issue.title,
            "issue_url": assignment.issue.url,
            "issue_priority_score": assignment.issue.priority_score or 0,
            "issue_state": assignment.issue.state,
            "developer_id": assignment.developer_id,
            "developer_name": assignment.developer.name,
            "developer_username": assignment.developer.github_username,
            "developer_skillset": assignment.developer.skillset.value,
            "assigned_at": assignment.assigned_at,
            "github_assigned": assignment.github_assigned
        })
    
    return result


# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring."""
    return {"status": "healthy", "service": "AI Issue Assignment Assistant"}


# Analytics endpoints

@app.get("/analytics/statistics")
@cache_result(prefix="analytics_stats", expiration=300)  # Cache for 5 minutes
async def get_analytics(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    db: Session = Depends(get_db)
):
    """
    Get comprehensive assignment analytics and statistics.
    
    Returns:
        - Total assignments
        - Success rate
        - Assignments by skillset
        - Top developers
        - Average resolution time
    """
    return analytics.get_assignment_statistics(db, start_date, end_date)


@app.get("/analytics/trends")
@cache_result(prefix="analytics_trends", expiration=600)  # Cache for 10 minutes
async def get_trends(
    days: int = 30,
    db: Session = Depends(get_db)
):
    """
    Get assignment trends over time.
    
    Shows daily assignment counts for the last N days.
    Useful for identifying patterns and workload distribution.
    """
    return analytics.get_trends(db, days)


@app.get("/analytics/developer-performance")
async def get_developer_performance(
    db: Session = Depends(get_db)
):
    """
    Get performance summary for all developers.
    
    Returns metrics like:
    - Total assignments
    - Resolution rate
    - Average resolution time
    - Current workload
    """
    return analytics.get_developer_performance_summary(db)


@app.post("/analytics/update-performance/{developer_id}")
async def update_developer_performance(
    developer_id: int,
    db: Session = Depends(get_db)
):
    """
    Update performance metrics for a specific developer.
    
    This recalculates:
    - Total issues assigned
    - Issues resolved
    - Average resolution time
    - Success rate
    - Current workload
    """
    perf = performance_tracker.update_developer_performance(db, developer_id)
    return {
        "message": "Performance updated successfully",
        "developer_id": developer_id,
        "performance": {
            "total_assigned": perf.total_issues_assigned,
            "resolved": perf.issues_resolved,
            "open": perf.issues_open,
            "success_rate": perf.success_rate,
            "avg_resolution_hours": perf.average_resolution_time_hours,
            "current_workload": perf.current_workload
        }
    }


@app.post("/analytics/update-all-performance")
async def update_all_developer_performance(
    db: Session = Depends(get_db)
):
    """
    Update performance metrics for all developers.
    
    Useful for batch updates or scheduled tasks.
    """
    performance_tracker.update_all_developers(db)
    return {"message": "All developer performance metrics updated successfully"}



# ============================================================================
# Task Management Pydantic Models (Linear-like Task Platform)
# ============================================================================

class TaskCreate(BaseModel):
    """Request model for creating a task."""
    title: str
    description: Optional[str] = None
    priority: Optional[str] = "medium"
    assignee_id: Optional[int] = None
    due_date: Optional[datetime] = None
    estimate: Optional[int] = None


class TaskUpdate(BaseModel):
    """Request model for updating a task."""
    title: Optional[str] = None
    description: Optional[str] = None
    priority: Optional[str] = None
    assignee_id: Optional[int] = None
    due_date: Optional[datetime] = None
    estimate: Optional[int] = None


class TaskActivityResponse(BaseModel):
    """Response model for task activity."""
    id: int
    task_id: int
    event_type: str
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    description: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class TaskResponse(BaseModel):
    """Response model for task."""
    id: int
    task_key: str
    title: str
    description: Optional[str]
    status: str
    priority: str
    assignee_id: Optional[int] = None
    reporter_id: Optional[int] = None
    due_date: Optional[datetime] = None
    estimate: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ============================================================================
# Task Management API Endpoints
# ============================================================================

@app.post("/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def create_task(
    req: TaskCreate,
    db: Session = Depends(get_db)
):
    """Create a new task."""
    try:
        # Use first developer as reporter if not specified
        reporter_id = db.query(Developer).first().id if db.query(Developer).first() else None
        if not reporter_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No developers found. Create a developer first."
            )
        
        task = task_service.create_task(
            db,
            title=req.title,
            description=req.description,
            priority=req.priority or "medium",
            assignee_id=req.assignee_id,
            reporter_id=reporter_id,
            due_date=req.due_date,
            estimate=req.estimate
        )
        return task
    except Exception as e:
        logger.error(f"Error creating task: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/tasks", response_model=dict)
async def list_tasks(
    status: Optional[str] = None,
    assignee_id: Optional[int] = None,
    priority: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db)
):
    """List tasks with filters."""
    try:
        tasks = task_service.list_tasks(
            db,
            status=status,
            assignee_id=assignee_id,
            priority=priority,
            search=search,
            limit=limit,
            offset=offset
        )
        return {
            "items": tasks,
            "count": len(tasks),
            "limit": limit,
            "offset": offset
        }
    except Exception as e:
        logger.error(f"Error listing tasks: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: int,
    db: Session = Depends(get_db)
):
    """Get task by ID."""
    task = task_service.get_task_by_id(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.get("/tasks/key/{task_key}", response_model=TaskResponse)
async def get_task_by_key(
    task_key: str,
    db: Session = Depends(get_db)
):
    """Get task by task key (e.g., ENG-123)."""
    task = task_service.get_task_by_key(db, task_key)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_key} not found")
    return task


@app.put("/tasks/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: int,
    req: TaskUpdate,
    db: Session = Depends(get_db)
):
    """Update task."""
    task = task_service.update_task(
        db,
        task_id,
        **req.dict(exclude_unset=True)
    )
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.delete("/tasks/{task_id}")
async def delete_task(
    task_id: int,
    db: Session = Depends(get_db)
):
    """Delete task (soft delete - sets status to canceled)."""
    success = task_service.delete_task(db, task_id)
    if not success:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"success": True, "message": "Task deleted"}


@app.post("/tasks/{task_id}/change-status")
async def change_task_status(
    task_id: int,
    status: str,
    db: Session = Depends(get_db)
):
    """Change task status."""
    task = task_service.change_status(db, task_id, status)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    activity = task_service.get_activity_log(db, task_id, limit=1)
    return {
        "task": task,
        "activity": activity[0] if activity else None
    }


@app.post("/tasks/{task_id}/assign")
async def assign_task(
    task_id: int,
    developer_id: int,
    db: Session = Depends(get_db)
):
    """Assign task to developer."""
    task = task_service.assign_task(db, task_id, developer_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"task": task}


@app.get("/tasks/{task_id}/activity")
async def get_task_activity(
    task_id: int,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """Get task activity log."""
    task = task_service.get_task_by_id(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    activities = task_service.get_activity_log(db, task_id, limit=limit)
    return {"activities": activities, "count": len(activities)}


@app.post("/tasks/search")
async def search_tasks(
    q: str,
    limit: int = 20,
    db: Session = Depends(get_db)
):
    """Search tasks by title, description, or key."""
    results = task_service.search_tasks(db, q, limit=limit)
    return {"results": results, "count": len(results)}


@app.get("/dashboard/summary")
@cache_result(prefix="dashboard", expiration=300)
async def dashboard_summary(db: Session = Depends(get_db)):
    """Get dashboard summary with task counts and recent activity."""
    summary = task_service.get_dashboard_summary(db)
    return summary


@app.get("/workflow-settings")
async def get_workflow_settings(db: Session = Depends(get_db)):
    """Get workflow automation settings."""
    settings = db.query(WorkflowSettings).first()
    if not settings:
        settings = WorkflowSettings()
        db.add(settings)
        db.commit()
    return {
        "auto_move_on_branch": bool(settings.auto_move_on_branch),
        "auto_move_on_pr_opened": bool(settings.auto_move_on_pr_opened),
        "auto_move_on_pr_merged": bool(settings.auto_move_on_pr_merged),
        "auto_move_on_pr_closed": bool(settings.auto_move_on_pr_closed),
        "task_key_prefix": settings.task_key_prefix,
        "next_task_number": settings.next_task_number
    }


@app.post("/workflow-settings")
async def update_workflow_settings(
    updates: dict,
    db: Session = Depends(get_db)
):
    """Update workflow automation settings."""
    settings = db.query(WorkflowSettings).first()
    if not settings:
        settings = WorkflowSettings()
        db.add(settings)
    
    for key, value in updates.items():
        if hasattr(settings, key):
            setattr(settings, key, value)
    
    db.commit()
    db.refresh(settings)
    return {
        "auto_move_on_branch": bool(settings.auto_move_on_branch),
        "auto_move_on_pr_opened": bool(settings.auto_move_on_pr_opened),
        "auto_move_on_pr_merged": bool(settings.auto_move_on_pr_merged),
        "auto_move_on_pr_closed": bool(settings.auto_move_on_pr_closed),
        "task_key_prefix": settings.task_key_prefix,
        "next_task_number": settings.next_task_number
    }


# Webhook endpoints

@app.post("/webhooks/github")
async def github_webhook(
    request: Request,
    db: Session = Depends(get_db)
):
    """
    GitHub webhook endpoint for automatic issue fetching, task automation, and PR handling.
    
    Configure this URL in your GitHub repository settings:
    Settings → Webhooks → Add webhook
    
    URL: https://your-domain.com/webhooks/github
    Content type: application/json
    Events: Select "Issues", "Pull requests", and "Pushes"
    Secret: Set GITHUB_WEBHOOK_SECRET in .env
    
    Supported events:
    - issues.opened: New issue → Auto-fetch and assign
    - issues.closed: Issue closed → Update status
    - issues.reopened: Issue reopened → Update status
    - pull_request.opened: PR opened → Link to task, move to in_review
    - pull_request.closed: PR closed → Move task to done (if merged) or in_progress (if not)
    - push: Code pushed → Extract task key, move task to in_progress
    """
    try:
        result = await webhook_handler.handle_webhook(request, db)
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Webhook handling error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing webhook: {str(e)}"
        )
