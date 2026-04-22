"""
Enhanced intelligent issue assignment engine.
Analyzes issues and matches them with the best developer based on:
- Skillset matching
- Workload balancing
- Priority scoring
- Developer performance
"""
from typing import Optional, List, Dict
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models import Issue, Developer, IssueAssignment, Skillset, DeveloperPerformance
from datetime import datetime, timezone
import re


class AssignmentEngine:
    """
    Engine for intelligent issue assignment based on keyword matching.
    """

    # Keywords mapping to skillsets
    SKILLSET_KEYWORDS = {
        Skillset.FRONTEND: [
            "frontend", "ui", "ux", "react", "vue", "angular", "javascript", "typescript",
            "css", "html", "sass", "less", "styling", "component", "button", "page",
            "layout", "responsive", "mobile", "design", "interface", "client-side"
        ],
        Skillset.BACKEND: [
            "backend", "api", "endpoint", "server", "python", "java", "node", "express",
            "django", "flask", "fastapi", "rest", "graphql", "authentication", "authorization",
            "middleware", "controller", "service", "business logic", "database query"
        ],
        Skillset.DATABASE: [
            "database", "sql", "postgresql", "mysql", "mongodb", "query", "schema",
            "migration", "index", "performance", "optimization", "table", "relation",
            "foreign key", "transaction", "backup", "data"
        ],
        Skillset.DEVOPS: [
            "devops", "deployment", "docker", "kubernetes", "ci/cd", "pipeline", "jenkins",
            "github actions", "aws", "azure", "gcp", "infrastructure", "server", "config",
            "environment", "build", "test", "monitoring", "logging", "scaling"
        ],
        Skillset.AI: [
            "ai", "ml", "machine learning", "deep learning", "neural network",
            "tensorflow", "pytorch", "model", "training", "inference",
            "nlp", "natural language", "computer vision", "data science", "algorithm"
        ]
    }

    def analyze_issue_skillset(self, title: str, description: str = "") -> Optional[Skillset]:
        """
        Analyze issue title and description to determine required skillset.
        Uses keyword matching with scoring system.
        
        Args:
            title: Issue title
            description: Issue description (optional)
            
        Returns:
            Detected skillset or None if unclear
        """
        # Combine title and description for analysis
        text = f"{title} {description}".lower()
        
        # Score each skillset based on keyword matches
        scores = {skillset: 0 for skillset in Skillset}
        
        for skillset, keywords in self.SKILLSET_KEYWORDS.items():
            for keyword in keywords:
                # Count occurrences (case-insensitive)
                pattern = re.compile(r'\b' + re.escape(keyword.lower()) + r'\b', re.IGNORECASE)
                matches = len(pattern.findall(text))
                scores[skillset] += matches
        
        # Find skillset with highest score
        max_score = max(scores.values())
        
        # Only return if there's a clear winner (score > 0)
        if max_score > 0:
            best_skillset = max(scores, key=scores.get)
            return best_skillset
        
        return None

    def find_best_developer(
        self, 
        db: Session, 
        required_skillset: Skillset,
        use_workload_balancing: bool = True
    ) -> Optional[Developer]:
        """
        Find the best developer for a given skillset with workload balancing.
        
        Enhanced version that considers:
        - Current workload (number of open issues)
        - Developer performance (success rate)
        - Availability
        
        Args:
            db: Database session
            required_skillset: Required skillset for the issue
            use_workload_balancing: If True, consider workload when selecting
            
        Returns:
            Best matching developer or None
        """
        if not use_workload_balancing:
            # Simple fallback: return first available developer
            return db.query(Developer).filter(
                Developer.skillset == required_skillset
            ).first()
        
        # Get all developers with matching skillset
        developers = db.query(Developer).filter(
            Developer.skillset == required_skillset
        ).all()
        
        if not developers:
            return None
        
        # Calculate workload and score for each developer
        developer_scores = []
        
        for dev in developers:
            # Get current workload (open assigned issues)
            open_assignments = db.query(IssueAssignment).join(Issue).filter(
                IssueAssignment.developer_id == dev.id,
                Issue.state == "open"
            ).count()
            
            # Get performance metrics if available
            perf = db.query(DeveloperPerformance).filter(
                DeveloperPerformance.developer_id == dev.id
            ).first()
            
            # Calculate score (lower is better for assignment)
            # Factors:
            # 1. Lower workload = better (multiply by 10 for weight)
            # 2. Higher success rate = better (subtract from score)
            # 3. Lower resolution time = better (subtract from score)
            
            score = open_assignments * 10  # Primary factor: current workload
            
            if perf:
                # Adjust score based on performance
                # Higher success rate reduces score (better developer)
                score -= (perf.success_rate / 10)
                # Lower resolution time reduces score (faster developer)
                if perf.average_resolution_time_hours > 0:
                    score -= (100 / perf.average_resolution_time_hours)
            
            developer_scores.append({
                "developer": dev,
                "workload": open_assignments,
                "score": score,
                "performance": perf
            })
        
        # Sort by score (ascending - lower is better)
        developer_scores.sort(key=lambda x: x["score"])
        
        # Return developer with lowest score (least workload, best performance)
        return developer_scores[0]["developer"]
    
    def calculate_developer_score(
        self,
        db: Session,
        developer: Developer,
        required_skillset: Optional[Skillset],
        issue_priority: int
    ) -> float:
        """
        Calculate comprehensive score for developer assignment.
        Lower score = better fit (like manager's mental calculation).
        
        Factors:
        1. Skill match (perfect match = big bonus)
        2. Current workload (fewer tasks = better)
        3. Experience level (senior for high priority, flexible for low)
        4. Performance metrics (success rate, speed)
        5. Priority weighting (high priority needs experienced devs)
        
        Args:
            db: Database session
            developer: Developer to score
            required_skillset: Required skillset for the issue (None if unclear)
            issue_priority: Priority score of the issue
            
        Returns:
            Score (lower is better)
        """
        base_score = 100.0
        
        # Factor 1: Skill Match (CRITICAL - manager always checks this first)
        if required_skillset:
            if developer.skillset == required_skillset:
                base_score -= 30  # Perfect match = big advantage
            else:
                base_score += 50  # Wrong skillset = major penalty
        else:
            # No clear skillset - small penalty but not disqualifying
            base_score += 5
        
        # Factor 2: Current Workload (manager balances workload)
        open_assignments = db.query(IssueAssignment).join(Issue).filter(
            IssueAssignment.developer_id == developer.id,
            Issue.state == "open"
        ).count()
        
        # Workload penalty: +5 per open issue (capped at 50)
        workload_penalty = min(open_assignments * 5, 50)
        base_score += workload_penalty
        
        # Factor 3: Experience Level (manager considers seniority)
        experience_bonus = 0
        # Use getattr with fallback in case column doesn't exist yet
        experience_level = getattr(developer, 'experience_level', 'mid')
        
        if issue_priority >= 50:  # High priority issues
            # High priority = prefer experienced developers
            if experience_level == "lead":
                experience_bonus = -25
            elif experience_level == "senior":
                experience_bonus = -20
            elif experience_level == "mid":
                experience_bonus = -5
            else:  # junior
                experience_bonus = +10  # Penalty for junior on high priority
        elif issue_priority >= 20:  # Medium priority
            if experience_level == "lead":
                experience_bonus = -15
            elif experience_level == "senior":
                experience_bonus = -10
            elif experience_level == "mid":
                experience_bonus = -5
        else:  # Low priority (good for learning)
            if experience_level == "junior":
                experience_bonus = -5  # Good opportunity for junior
        
        base_score += experience_bonus
        
        # Factor 4: Performance Metrics (manager knows who's reliable)
        perf = db.query(DeveloperPerformance).filter(
            DeveloperPerformance.developer_id == developer.id
        ).first()
        
        if perf:
            # High success rate = reliable developer
            if perf.success_rate >= 80:
                base_score -= 15
            elif perf.success_rate < 50:
                base_score += 10  # Penalty for low success rate
            
            # Fast resolution = efficient developer
            if perf.average_resolution_time_hours > 0:
                if perf.average_resolution_time_hours < 24:
                    base_score -= 10  # Fast resolver
                elif perf.average_resolution_time_hours > 72:
                    base_score += 5  # Slow resolver
        
        return base_score
    
    def calculate_priority_score(self, issue: Issue) -> int:
        """
        Calculate priority score for an issue.
        
        Higher score = higher priority (more urgent).
        
        Factors considered:
        1. GitHub labels (bug, critical, urgent, etc.)
        2. Age of issue (older = higher priority)
        3. Comments/activity (more comments = more urgent)
        4. Mentions (@username in description)
        
        Returns:
            Priority score (0-100+)
        """
        score = 0
        
        # Factor 1: Labels (GitHub labels stored as JSON)
        if issue.labels:
            label_weights = {
                "bug": 15,
                "critical": 20,
                "urgent": 25,
                "high-priority": 18,
                "security": 22,
                "blocker": 30,
                "enhancement": 5,
                "documentation": 3
            }
            
            for label in issue.labels:
                if isinstance(label, dict):
                    label_name = label.get("name", "").lower()
                else:
                    label_name = str(label).lower()
                
                score += label_weights.get(label_name, 0)
        
        # Factor 2: Age of issue (older = higher priority)
        # Issues open for more than 7 days get priority boost
        if issue.github_created_at:
            # Handle timezone-aware and naive datetimes properly
            if issue.github_created_at.tzinfo:
                # Issue datetime is timezone-aware, use UTC for comparison
                now = datetime.now(timezone.utc)
                issue_date = issue.github_created_at
            else:
                # Issue datetime is naive, use naive datetime
                now = datetime.now()
                issue_date = issue.github_created_at
            
            days_open = (now - issue_date).days
            if days_open > 30:
                score += 20  # Very old issues get extra priority
            elif days_open > 7:
                score += min(days_open - 7, 15)  # Max 15 points for age
        
        # Factor 3: Comments count (more discussion = more urgent)
        if issue.comments_count:
            score += min(issue.comments_count * 2, 10)  # Max 10 points
        
        # Factor 4: Mentions in description
        if issue.description and "@" in issue.description:
            mention_count = issue.description.count("@")
            score += min(mention_count * 3, 10)  # Max 10 points
        
        # Factor 5: Keywords indicating urgency
        urgent_keywords = ["urgent", "asap", "critical", "blocking", "broken", "down"]
        text = f"{issue.title} {issue.description or ''}".lower()
        for keyword in urgent_keywords:
            if keyword in text:
                score += 5
        
        return int(score)

    def assign_issue(
        self, 
        db: Session, 
        issue: Issue, 
        developer: Developer
    ) -> IssueAssignment:
        """
        Create an assignment record linking issue to developer.
        
        Args:
            db: Database session
            issue: Issue to assign
            developer: Developer to assign to
            
        Returns:
            Created assignment record
        """
        # Check if assignment already exists
        existing = db.query(IssueAssignment).filter(
            IssueAssignment.issue_id == issue.id,
            IssueAssignment.developer_id == developer.id
        ).first()
        
        if existing:
            return existing
        
        # Create new assignment
        assignment = IssueAssignment(
            issue_id=issue.id,
            developer_id=developer.id
        )
        db.add(assignment)
        db.commit()
        db.refresh(assignment)
        
        return assignment

    def process_issue_assignment(
        self, 
        db: Session, 
        issue: Issue,
        use_workload_balancing: bool = True,
        calculate_priority: bool = True,
        auto_assign_github: bool = True
    ) -> Optional[IssueAssignment]:
        """
        Complete assignment process with enhanced features.
        
        Steps:
        1. Calculate priority score (if enabled)
        2. Analyze issue to determine required skillset
        3. Find best developer (with workload balancing)
        4. Create assignment
        
        Args:
            db: Database session
            issue: Issue to process
            use_workload_balancing: If True, consider workload when selecting developer
            calculate_priority: If True, calculate and store priority score
            
        Returns:
            Assignment record if successful, None otherwise
        """
        # Calculate and store priority score
        if calculate_priority:
            issue.priority_score = self.calculate_priority_score(issue)
            db.commit()
        
        # Analyze issue to determine required skillset
        required_skillset = self.analyze_issue_skillset(
            issue.title, 
            issue.description or ""
        )
        
        # Get priority score for scoring
        priority_score = issue.priority_score or 0
        
        # Find all candidate developers
        if required_skillset:
            candidates = db.query(Developer).filter(
                Developer.skillset == required_skillset
            ).all()
        else:
            # No clear skillset - consider all developers
            candidates = db.query(Developer).all()
        
        if not candidates:
            return None
        
        # Score all candidates using manager-like scoring
        developer_scores = []
        for dev in candidates:
            score = self.calculate_developer_score(
                db, dev, required_skillset, priority_score
            )
            developer_scores.append({
                "developer": dev,
                "score": score
            })
        
        # Select best developer (lowest score = best fit)
        developer_scores.sort(key=lambda x: x["score"])
        developer = developer_scores[0]["developer"]
        
        # Create assignment
        assignment = self.assign_issue(db, issue, developer)
        
        # Note: GitHub assignment should be handled in async endpoints
        # This method is synchronous, so GitHub assignment is done separately
        
        return assignment
    
    def assign_issues_by_priority(
        self,
        db: Session,
        issues: List[Issue],
        use_workload_balancing: bool = True
    ) -> List[IssueAssignment]:
        """
        Assign multiple issues, prioritizing high-priority ones first.
        
        This ensures urgent issues are handled before less critical ones.
        
        Args:
            db: Database session
            issues: List of issues to assign
            use_workload_balancing: If True, consider workload when selecting
            
        Returns:
            List of created assignments
        """
        # Calculate priority for all issues
        for issue in issues:
            issue.priority_score = self.calculate_priority_score(issue)
        
        db.commit()
        
        # Sort by priority (descending - highest priority first)
        sorted_issues = sorted(
            issues, 
            key=lambda x: x.priority_score, 
            reverse=True
        )
        
        # Assign in priority order
        assignments = []
        for issue in sorted_issues:
            assignment = self.process_issue_assignment(
                db, 
                issue,
                use_workload_balancing=use_workload_balancing,
                calculate_priority=False  # Already calculated
            )
            if assignment:
                assignments.append(assignment)
        
        return assignments
    
    async def assign_issue_to_best_developer(
        self,
        db: Session,
        issue_id: int,
        auto_assign_github: bool = True
    ) -> Optional[Dict]:
        """
        Complete automated assignment pipeline - works like a manager.
        
        Steps:
        1. Fetch the issue
        2. Detect required skillset from title/description
        3. Calculate issue priority
        4. Score all matching developers
        5. Select best developer
        6. Create assignment in database
        7. Assign on GitHub automatically
        8. Update workload metrics
        
        Args:
            db: Database session
            issue_id: ID of the issue to assign
            auto_assign_github: If True, assign on GitHub. Defaults to True.
            
        Returns:
            Assignment details with developer info, or None if failed
        """
        from app.github_service import GitHubService
        from app.analytics import PerformanceTracker
        
        github_service = GitHubService()
        performance_tracker = PerformanceTracker()
        
        # Step 1: Fetch issue
        issue = db.query(Issue).filter(Issue.id == issue_id).first()
        if not issue:
            return None
        
        # Step 2: Detect required skillset
        required_skillset = self.analyze_issue_skillset(
            issue.title,
            issue.description or ""
        )
        
        # Step 3: Calculate priority
        priority_score = self.calculate_priority_score(issue)
        issue.priority_score = priority_score
        db.commit()
        
        # Step 4: Find all matching developers
        if required_skillset:
            candidates = db.query(Developer).filter(
                Developer.skillset == required_skillset
            ).all()
        else:
            # No clear skillset - consider all developers
            candidates = db.query(Developer).all()
        
        if not candidates:
            return None
        
        # Step 5: Score all candidates
        developer_scores = []
        for dev in candidates:
            score = self.calculate_developer_score(
                db, dev, required_skillset, priority_score
            )
            developer_scores.append({
                "developer": dev,
                "score": score
            })
        
        # Step 6: Select best developer (lowest score = best fit)
        developer_scores.sort(key=lambda x: x["score"])
        best_developer = developer_scores[0]["developer"]
        
        # Step 7: Create assignment
        assignment = self.assign_issue(db, issue, best_developer)
        
        # Step 8: Assign on GitHub automatically
        github_assigned = False
        if auto_assign_github and issue.github_issue_id > 0:  # Only for real GitHub issues
            try:
                success = await github_service.assign_developer_to_issue(
                    issue.github_issue_id,
                    best_developer.github_username
                )
                if success:
                    assignment.github_assigned = "yes"
                    db.commit()
                    github_assigned = True
            except Exception as e:
                print(f"Failed to assign on GitHub: {e}")
        
        # Step 9: Send notification
        from app.integrations.notification_service import NotificationService
        notification_svc = NotificationService()
        try:
            await notification_svc.notify_assignment(
                db, assignment, issue, best_developer
            )
        except Exception as e:
            print(f"Notification failed: {e}")
        
        # Step 10: Update performance metrics
        performance_tracker.update_developer_performance(db, best_developer.id)
        
        return {
            "assignment_id": assignment.id,
            "issue_id": issue.id,
            "issue_title": issue.title,
            "issue_priority": priority_score,
            "developer_id": best_developer.id,
            "developer_name": best_developer.name,
            "developer_username": best_developer.github_username,
            "developer_skillset": best_developer.skillset.value,
            "developer_experience": getattr(best_developer, 'experience_level', 'mid'),
            "score": developer_scores[0]["score"],
            "github_assigned": github_assigned,
            "assigned_at": assignment.assigned_at
        }
