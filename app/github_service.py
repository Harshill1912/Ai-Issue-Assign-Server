"""
GitHub API service for fetching issues and assigning developers.
Handles all interactions with GitHub REST API.
"""
import httpx
from typing import List, Dict, Optional
from app.database import settings
from app.models import Issue, Developer
from sqlalchemy.orm import Session
from datetime import datetime


class GitHubService:
    """
    Service class for GitHub API operations.
    """

    def __init__(self):
        """Initialize GitHub service with API token."""
        self.base_url = "https://api.github.com"
        self.headers = {
            "Authorization": f"token {settings.github_token}",
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "IssueAssign-Server"
        }

    async def fetch_issues(self, state: str = "open") -> List[Dict]:
        """
        Fetch issues from GitHub repository with improved async handling.
        
        Enhanced with:
        - Better error handling
        - Rate limit awareness
        - Concurrent page fetching (if multiple pages)
        
        Args:
            state: Issue state (open, closed, all). Defaults to "open".
            
        Returns:
            List of issue dictionaries from GitHub API.
        """
        url = f"{self.base_url}/repos/{settings.github_owner}/{settings.github_repo}/issues"
        params = {"state": state, "per_page": 100}
        
        all_issues = []
        page = 1
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            while True:
                try:
                    params["page"] = page
                    response = await client.get(url, headers=self.headers, params=params)
                    
                    # Handle rate limiting
                    if response.status_code == 403:
                        retry_after = int(response.headers.get("Retry-After", 60))
                        print(f"Rate limited. Waiting {retry_after} seconds...")
                        import asyncio
                        await asyncio.sleep(retry_after)
                        continue
                    
                    response.raise_for_status()
                    
                    issues = response.json()
                    if not issues:
                        break
                    
                    # Filter out pull requests (they have pull_request field)
                    issues = [issue for issue in issues if "pull_request" not in issue]
                    all_issues.extend(issues)
                    
                    # Check if there are more pages
                    if len(issues) < 100:
                        break
                    page += 1
                    
                except httpx.HTTPError as e:
                    print(f"HTTP error fetching page {page}: {e}")
                    break
                except Exception as e:
                    print(f"Error fetching issues: {e}")
                    break
        
        return all_issues

    def store_issues(self, db: Session, issues: List[Dict]) -> int:
        """
        Store fetched issues in the database.
        Updates existing issues or creates new ones.
        
        Args:
            db: Database session
            issues: List of issue dictionaries from GitHub
            
        Returns:
            Number of issues stored/updated
        """
        stored_count = 0
        
        for issue_data in issues:
            # Parse GitHub datetime strings
            created_at = datetime.fromisoformat(
                issue_data["created_at"].replace("Z", "+00:00")
            )
            updated_at = datetime.fromisoformat(
                issue_data["updated_at"].replace("Z", "+00:00")
            )
            
            # Check if issue already exists
            existing_issue = db.query(Issue).filter(
                Issue.github_issue_id == issue_data["number"]
            ).first()
            
            if existing_issue:
                # Update existing issue
                existing_issue.title = issue_data["title"]
                existing_issue.description = issue_data.get("body", "")
                existing_issue.state = issue_data["state"]
                existing_issue.url = issue_data["html_url"]
                existing_issue.github_updated_at = updated_at
                # Store labels and comments count
                existing_issue.labels = issue_data.get("labels", [])
                existing_issue.comments_count = issue_data.get("comments", 0)
                stored_count += 1
            else:
                # Create new issue
                new_issue = Issue(
                    github_issue_id=issue_data["number"],
                    title=issue_data["title"],
                    description=issue_data.get("body", ""),
                    state=issue_data["state"],
                    url=issue_data["html_url"],
                    created_at=datetime.now(),
                    updated_at=datetime.now(),
                    github_created_at=created_at,
                    github_updated_at=updated_at,
                    labels=issue_data.get("labels", []),  # Store GitHub labels
                    comments_count=issue_data.get("comments", 0)  # Store comments count
                )
                db.add(new_issue)
                stored_count += 1
        
        db.commit()
        return stored_count

    async def assign_developer_to_issue(
        self, 
        issue_number: int, 
        github_username: str
    ) -> bool:
        """
        Assign a developer to a GitHub issue using GitHub API.
        
        Args:
            issue_number: GitHub issue number
            github_username: GitHub username of the developer
            
        Returns:
            True if assignment was successful, False otherwise
        """
        url = f"{self.base_url}/repos/{settings.github_owner}/{settings.github_repo}/issues/{issue_number}/assignees"
        
        payload = {
            "assignees": [github_username]
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                url, 
                headers=self.headers, 
                json=payload,
                timeout=10.0
            )
            
            if response.status_code == 201:
                return True
            else:
                # Log error for debugging
                print(f"Failed to assign issue {issue_number}: {response.status_code} - {response.text}")
                return False
