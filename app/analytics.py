"""
Analytics module for assignment history and performance tracking.
Provides insights into assignment patterns, trends, and developer performance.
"""
from typing import Dict, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func, Date, and_
from datetime import datetime, timedelta
from app.models import (
    Issue, Developer, IssueAssignment, DeveloperPerformance, Skillset
)


class PerformanceTracker:
    """
    Track and update developer performance metrics.
    
    Why track performance:
    - Identify top performers
    - Balance workload across team
    - Make data-driven assignment decisions
    - Measure team productivity
    """
    
    def update_developer_performance(
        self,
        db: Session,
        developer_id: int
    ) -> DeveloperPerformance:
        """
        Calculate and update performance metrics for a developer.
        
        Metrics calculated:
        - Total issues assigned
        - Issues resolved
        - Average resolution time
        - Success rate (resolved / assigned)
        - Current workload (open issues)
        """
        # Get all assignments for developer
        assignments = db.query(IssueAssignment).filter(
            IssueAssignment.developer_id == developer_id
        ).join(Issue).all()
        
        total = len(assignments)
        resolved = sum(1 for a in assignments if a.issue.state == "closed")
        open_count = sum(1 for a in assignments if a.issue.state == "open")
        
        # Calculate average resolution time for resolved issues
        resolved_assignments = [
            a for a in assignments
            if a.issue.state == "closed" and a.issue.github_updated_at
        ]
        
        if resolved_assignments:
            resolution_times = [
                (a.issue.github_updated_at - a.assigned_at).total_seconds() / 3600
                for a in resolved_assignments
            ]
            avg_time = sum(resolution_times) / len(resolution_times)
        else:
            avg_time = 0.0
        
        # Calculate success rate
        success_rate = (resolved / total * 100) if total > 0 else 0.0
        
        # Update or create performance record
        perf = db.query(DeveloperPerformance).filter(
            DeveloperPerformance.developer_id == developer_id
        ).first()
        
        if not perf:
            perf = DeveloperPerformance(developer_id=developer_id)
            db.add(perf)
        
        perf.total_issues_assigned = total
        perf.issues_resolved = resolved
        perf.issues_open = open_count
        perf.current_workload = open_count
        perf.average_resolution_time_hours = round(avg_time, 2)
        perf.success_rate = round(success_rate, 2)
        perf.last_updated = datetime.now()
        
        db.commit()
        db.refresh(perf)
        
        return perf
    
    def update_all_developers(self, db: Session):
        """Update performance metrics for all developers."""
        developers = db.query(Developer).all()
        for dev in developers:
            self.update_developer_performance(db, dev.id)


class AssignmentAnalytics:
    """
    Provide analytics on assignment history and trends.
    
    Analytics help answer questions like:
    - How many issues are assigned per day?
    - Which skillset has the most assignments?
    - Who are the top performers?
    - What's the average resolution time?
    """
    
    def get_assignment_statistics(
        self,
        db: Session,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict:
        """
        Get comprehensive assignment statistics.
        
        Returns:
            - Total assignments
            - Success rate
            - Assignments by skillset
            - Top developers
            - Average resolution time
        """
        query = db.query(IssueAssignment)
        
        if start_date:
            query = query.filter(IssueAssignment.assigned_at >= start_date)
        if end_date:
            query = query.filter(IssueAssignment.assigned_at <= end_date)
        
        # Total assignments
        total = query.count()
        
        # Assignments by skillset
        by_skillset = db.query(
            Developer.skillset,
            func.count(IssueAssignment.id).label('count')
        ).join(
            IssueAssignment, Developer.id == IssueAssignment.developer_id
        )
        
        if start_date:
            by_skillset = by_skillset.filter(IssueAssignment.assigned_at >= start_date)
        if end_date:
            by_skillset = by_skillset.filter(IssueAssignment.assigned_at <= end_date)
        
        by_skillset = by_skillset.group_by(Developer.skillset).all()
        
        # Top developers by assignments
        top_developers_query = db.query(
            Developer.name,
            Developer.github_username,
            func.count(IssueAssignment.id).label('assignments')
        ).join(
            IssueAssignment, Developer.id == IssueAssignment.developer_id
        )
        
        if start_date:
            top_developers_query = top_developers_query.filter(
                IssueAssignment.assigned_at >= start_date
            )
        if end_date:
            top_developers_query = top_developers_query.filter(
                IssueAssignment.assigned_at <= end_date
            )
        
        top_developers = top_developers_query.group_by(
            Developer.id
        ).order_by(
            func.count(IssueAssignment.id).desc()
        ).limit(10).all()
        
        # Assignment success rate (closed / total)
        successful = db.query(IssueAssignment).join(Issue).filter(
            Issue.state == "closed"
        )
        
        if start_date:
            successful = successful.filter(IssueAssignment.assigned_at >= start_date)
        if end_date:
            successful = successful.filter(IssueAssignment.assigned_at <= end_date)
        
        successful_count = successful.count()
        success_rate = (successful_count / total * 100) if total > 0 else 0
        
        # Average resolution time
        avg_resolution = self._calculate_avg_resolution_time(db, start_date, end_date)
        
        return {
            "total_assignments": total,
            "successful_assignments": successful_count,
            "success_rate": round(success_rate, 2),
            "by_skillset": {s.value: c for s, c in by_skillset},
            "top_developers": [
                {"name": name, "username": username, "assignments": count}
                for name, username, count in top_developers
            ],
            "average_resolution_time_hours": avg_resolution
        }
    
    def get_trends(self, db: Session, days: int = 30) -> Dict:
        """
        Get assignment trends over time.
        
        Shows daily assignment counts for the last N days.
        Useful for identifying patterns and workload distribution.
        """
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        daily_assignments = db.query(
            func.date(IssueAssignment.assigned_at).label('date'),
            func.count(IssueAssignment.id).label('count')
        ).filter(
            IssueAssignment.assigned_at >= start_date
        ).group_by(
            func.date(IssueAssignment.assigned_at)
        ).order_by('date').all()
        
        return {
            "period_days": days,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "daily_assignments": [
                {"date": str(date), "count": count}
                for date, count in daily_assignments
            ],
            "total_in_period": sum(count for _, count in daily_assignments),
            "average_per_day": round(
                sum(count for _, count in daily_assignments) / days, 2
            ) if days > 0 else 0
        }
    
    def get_developer_performance_summary(
        self,
        db: Session
    ) -> List[Dict]:
        """
        Get performance summary for all developers.
        
        Returns metrics like:
        - Total assignments
        - Resolution rate
        - Average resolution time
        - Current workload
        """
        performances = db.query(DeveloperPerformance).join(Developer).all()
        
        return [
            {
                "developer_id": perf.developer_id,
                "developer_name": perf.developer.name,
                "github_username": perf.developer.github_username,
                "skillset": perf.developer.skillset.value,
                "total_assigned": perf.total_issues_assigned,
                "resolved": perf.issues_resolved,
                "open": perf.issues_open,
                "success_rate": perf.success_rate,
                "avg_resolution_hours": perf.average_resolution_time_hours,
                "current_workload": perf.current_workload
            }
            for perf in performances
        ]
    
    def _calculate_avg_resolution_time(
        self,
        db: Session,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> float:
        """Calculate average resolution time for closed issues."""
        query = db.query(IssueAssignment).join(Issue).filter(
            Issue.state == "closed",
            Issue.github_updated_at.isnot(None)
        )
        
        if start_date:
            query = query.filter(IssueAssignment.assigned_at >= start_date)
        if end_date:
            query = query.filter(IssueAssignment.assigned_at <= end_date)
        
        assignments = query.all()
        
        if not assignments:
            return 0.0
        
        resolution_times = [
            (a.issue.github_updated_at - a.assigned_at).total_seconds() / 3600
            for a in assignments
            if a.issue.github_updated_at
        ]
        
        return round(sum(resolution_times) / len(resolution_times), 2) if resolution_times else 0.0
