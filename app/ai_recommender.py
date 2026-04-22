"""
AI-powered solution recommendation engine.
Uses TF-IDF vector similarity to find similar historical issues and suggest solutions.
"""
from typing import Optional, Dict, List
from sqlalchemy.orm import Session
from app.models import Issue, HistoricalIssue
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np


class AIRecommender:
    """
    AI recommendation engine using TF-IDF and cosine similarity.
    """

    def __init__(self):
        """Initialize the recommender with TF-IDF vectorizer."""
        self.vectorizer = TfidfVectorizer(
            max_features=1000,
            stop_words='english',
            ngram_range=(1, 2),  # Unigrams and bigrams
            min_df=1,
            max_df=0.95
        )

    def prepare_text(self, title: str, description: str = "") -> str:
        """
        Prepare text for vectorization by combining title and description.
        
        Args:
            title: Issue title
            description: Issue description
            
        Returns:
            Combined and cleaned text
        """
        return f"{title} {description}".strip()

    def find_similar_issues(
        self, 
        db: Session, 
        current_issue: Issue, 
        top_n: int = 3
    ) -> List[Dict]:
        """
        Find similar historical issues using TF-IDF similarity.
        
        Args:
            db: Database session
            current_issue: Current issue to find similarities for
            top_n: Number of similar issues to return
            
        Returns:
            List of similar issues with similarity scores and solutions
        """
        # Get all historical issues
        historical_issues = db.query(HistoricalIssue).all()
        
        if not historical_issues:
            return []
        
        # Prepare texts
        current_text = self.prepare_text(
            current_issue.title, 
            current_issue.description or ""
        )
        
        historical_texts = [
            self.prepare_text(hi.title, hi.description or "")
            for hi in historical_issues
        ]
        
        # Combine all texts for vectorization
        all_texts = [current_text] + historical_texts
        
        try:
            # Fit and transform all texts
            tfidf_matrix = self.vectorizer.fit_transform(all_texts)
            
            # Get similarity scores (first vector is current issue)
            similarity_scores = cosine_similarity(
                tfidf_matrix[0:1], 
                tfidf_matrix[1:]
            )[0]
            
            # Get top N similar issues
            top_indices = np.argsort(similarity_scores)[::-1][:top_n]
            
            results = []
            for idx in top_indices:
                if similarity_scores[idx] > 0:  # Only include if similarity > 0
                    historical_issue = historical_issues[idx]
                    results.append({
                        "similarity_score": float(similarity_scores[idx]),
                        "historical_issue_id": historical_issue.id,
                        "title": historical_issue.title,
                        "solution": historical_issue.solution,
                        "skillset_required": historical_issue.skillset_required.value if historical_issue.skillset_required else None
                    })
            
            return results
            
        except Exception as e:
            # Handle edge cases (e.g., empty vocabulary)
            print(f"Error in similarity calculation: {e}")
            return []

    def suggest_solution(
        self, 
        db: Session, 
        issue_id: int
    ) -> Optional[Dict]:
        """
        Generate solution suggestion for an issue.
        
        Args:
            db: Database session
            issue_id: ID of the issue to get suggestion for
            
        Returns:
            Dictionary with suggested solutions or None if issue not found
        """
        # Get the issue
        issue = db.query(Issue).filter(Issue.id == issue_id).first()
        
        if not issue:
            return None
        
        # Find similar issues
        similar_issues = self.find_similar_issues(db, issue)
        
        if not similar_issues:
            return {
                "issue_id": issue_id,
                "issue_title": issue.title,
                "suggestions": [],
                "message": "No similar historical issues found."
            }
        
        # Format response
        return {
            "issue_id": issue_id,
            "issue_title": issue.title,
            "suggestions": similar_issues,
            "message": f"Found {len(similar_issues)} similar issue(s) with solutions."
        }
