"""
Task reference parser utility.
Extracts task keys from PR titles, branches, commit messages, etc.
"""
import re
import logging
from typing import Optional, List

logger = logging.getLogger(__name__)


class TaskReferenceParser:
    """
    Parses task references from various GitHub text sources.
    Supports formats like ENG-123, PROJ-456, etc.
    """

    # Regex pattern to match task keys (e.g., ENG-123, PROJ-456)
    TASK_KEY_PATTERN = r'([A-Z]+)-(\d+)'

    @staticmethod
    def extract_task_key(text: str) -> Optional[str]:
        """
        Extract first task key from text.
        
        Args:
            text: Text to search
            
        Returns:
            First task key found (e.g., "ENG-123") or None
        """
        if not text:
            return None
        
        match = re.search(TaskReferenceParser.TASK_KEY_PATTERN, text)
        return match.group(0) if match else None

    @staticmethod
    def extract_all_task_keys(text: str) -> List[str]:
        """
        Extract all task keys from text.
        
        Args:
            text: Text to search
            
        Returns:
            List of unique task keys found
        """
        if not text:
            return []
        
        matches = re.findall(TaskReferenceParser.TASK_KEY_PATTERN, text)
        # Convert back to full format (group 1 and 2 -> "ENG-123")
        keys = [f"{m[0]}-{m[1]}" for m in matches]
        return list(set(keys))  # Remove duplicates

    @staticmethod
    def parse_pr_title(pr_title: str) -> Optional[str]:
        """
        Extract task key from PR title.
        
        Supports formats:
        - "[ENG-123] Fix auth bug"
        - "ENG-123: Add new feature"
        - "Fix ENG-456 bug"
        
        Args:
            pr_title: PR title
            
        Returns:
            Task key or None
        """
        return TaskReferenceParser.extract_task_key(pr_title)

    @staticmethod
    def parse_pr_body(pr_body: str) -> List[str]:
        """
        Extract all task keys from PR description.
        
        Supports:
        - "Fixes ENG-123"
        - "Closes ENG-123, ENG-124"
        - "Related to ENG-456"
        
        Args:
            pr_body: PR description/body
            
        Returns:
            List of task keys found
        """
        if not pr_body:
            return []
        
        # Look for common patterns like "Fixes ENG-123" or "Closes ENG-123"
        keys = TaskReferenceParser.extract_all_task_keys(pr_body)
        return keys

    @staticmethod
    def parse_branch_name(branch_name: str) -> Optional[str]:
        """
        Extract task key from branch name.
        
        Supports formats:
        - "feature/ENG-123-add-auth"
        - "fix/ENG-456-bug-fix"
        - "ENG-789-new-feature"
        - "release/ENG-100"
        
        Args:
            branch_name: Git branch name
            
        Returns:
            Task key or None
        """
        return TaskReferenceParser.extract_task_key(branch_name)

    @staticmethod
    def parse_commit_messages(commits: List[dict]) -> List[str]:
        """
        Extract task keys from commit messages.
        
        Each commit should have a 'message' field.
        
        Args:
            commits: List of commit dicts with 'message' field
            
        Returns:
            List of unique task keys found
        """
        if not commits:
            return []
        
        all_keys = []
        for commit in commits:
            if isinstance(commit, dict) and 'message' in commit:
                keys = TaskReferenceParser.extract_all_task_keys(commit['message'])
                all_keys.extend(keys)
        
        return list(set(all_keys))  # Remove duplicates

    @staticmethod
    def parse_github_payload_pr(pr_payload: dict) -> Optional[str]:
        """
        Extract task key from complete GitHub PR payload.
        Checks title and body.
        
        Args:
            pr_payload: GitHub PR webhook payload
            
        Returns:
            Task key or None
        """
        if not pr_payload:
            return None
        
        # Check title first
        title = pr_payload.get('pull_request', {}).get('title', '')
        if title:
            key = TaskReferenceParser.parse_pr_title(title)
            if key:
                return key
        
        # Check body
        body = pr_payload.get('pull_request', {}).get('body', '')
        if body:
            keys = TaskReferenceParser.parse_pr_body(body)
            if keys:
                return keys[0]  # Return first key
        
        return None

    @staticmethod
    def parse_github_payload_push(push_payload: dict) -> List[str]:
        """
        Extract task keys from GitHub push payload.
        Checks branch name and all commit messages.
        
        Args:
            push_payload: GitHub push webhook payload
            
        Returns:
            List of task keys found
        """
        if not push_payload:
            return []
        
        all_keys = []
        
        # Check branch name
        ref = push_payload.get('ref', '')  # e.g., "refs/heads/feature/ENG-123-auth"
        if ref:
            # Extract branch name from ref
            branch = ref.split('/')[-1]  # Get last part
            key = TaskReferenceParser.parse_branch_name(branch)
            if key:
                all_keys.append(key)
        
        # Check commit messages
        commits = push_payload.get('commits', [])
        if commits:
            commit_keys = TaskReferenceParser.parse_commit_messages(commits)
            all_keys.extend(commit_keys)
        
        return list(set(all_keys))  # Remove duplicates
