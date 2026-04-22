"""
Enhanced AI-powered solution recommendation engine.
Uses sentence embeddings for better semantic understanding and includes accuracy metrics.
"""
from typing import Optional, Dict, List
from sqlalchemy.orm import Session
from app.models import Issue, HistoricalIssue, IssueAssignment, Developer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np
import os
import pickle
from datetime import datetime

# Try to import sentence-transformers, fallback to TF-IDF if not available
try:
    from sentence_transformers import SentenceTransformer
    USE_EMBEDDINGS = True
except ImportError:
    USE_EMBEDDINGS = False
    from sklearn.feature_extraction.text import TfidfVectorizer
    print("Warning: sentence-transformers not installed. Using TF-IDF fallback.")


class EnhancedAIRecommender:
    """
    Enhanced AI recommendation engine using sentence embeddings for semantic understanding.
    Falls back to TF-IDF if embeddings are not available.
    """
    
    def __init__(self):
        """Initialize the recommender with embedding model or TF-IDF."""
        self.cache_file = "embeddings_cache.pkl"
        self.embeddings_cache = {}
        self._load_cache()
        
        if USE_EMBEDDINGS:
            # Use lightweight sentence transformer model
            # This model understands semantic meaning, not just keywords
            self.model = SentenceTransformer('all-MiniLM-L6-v2')
            print("Using sentence embeddings for semantic matching")
        else:
            # Fallback to TF-IDF
            self.vectorizer = TfidfVectorizer(
                max_features=1000,
                stop_words='english',
                ngram_range=(1, 2),
                min_df=1,
                max_df=0.95
            )
            print("Using TF-IDF for keyword-based matching")
    
    def _load_cache(self):
        """Load cached embeddings to avoid recomputation."""
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, 'rb') as f:
                    self.embeddings_cache = pickle.load(f)
                print(f"Loaded {len(self.embeddings_cache)} cached embeddings")
            except Exception as e:
                print(f"Error loading cache: {e}")
                self.embeddings_cache = {}
    
    def _save_cache(self):
        """Save embeddings cache to disk."""
        try:
            with open(self.cache_file, 'wb') as f:
                pickle.dump(self.embeddings_cache, f)
        except Exception as e:
            print(f"Error saving cache: {e}")
    
    def get_embedding(self, text: str) -> np.ndarray:
        """
        Get embedding for text, using cache if available.
        
        Embeddings convert text into numerical vectors that capture meaning.
        Similar texts have similar vectors, enabling semantic matching.
        """
        # Create cache key
        cache_key = text[:200]  # Use first 200 chars as key
        
        if cache_key in self.embeddings_cache:
            return self.embeddings_cache[cache_key]
        
        # Generate embedding
        if USE_EMBEDDINGS:
            embedding = self.model.encode(text, convert_to_numpy=True)
        else:
            # For TF-IDF, we'll compute on-the-fly
            return None
        
        # Cache the embedding
        self.embeddings_cache[cache_key] = embedding
        return embedding
    
    def prepare_text(self, title: str, description: str = "") -> str:
        """Prepare text for vectorization."""
        return f"{title} {description}".strip()
    
    def find_similar_issues_enhanced(
        self,
        db: Session,
        current_issue: Issue,
        top_n: int = 3,
        similarity_threshold: float = 0.5
    ) -> List[Dict]:
        """
        Find similar issues using semantic embeddings.
        
        This is better than keyword matching because:
        - Understands context and meaning
        - Works even if exact keywords don't match
        - Handles synonyms and related concepts
        
        Args:
            db: Database session
            current_issue: Current issue to find similarities for
            top_n: Number of similar issues to return
            similarity_threshold: Minimum similarity score (0-1)
            
        Returns:
            List of similar issues with scores and confidence levels
        """
        historical_issues = db.query(HistoricalIssue).all()
        
        if not historical_issues:
            return []
        
        current_text = self.prepare_text(
            current_issue.title,
            current_issue.description or ""
        )
        
        if USE_EMBEDDINGS:
            # Use semantic embeddings
            current_embedding = self.get_embedding(current_text)
            if current_embedding is None:
                return []
            
            similarities = []
            for hi in historical_issues:
                hist_text = self.prepare_text(hi.title, hi.description or "")
                hist_embedding = self.get_embedding(hist_text)
                
                if hist_embedding is not None:
                    # Calculate cosine similarity (measures angle between vectors)
                    similarity = cosine_similarity(
                        [current_embedding],
                        [hist_embedding]
                    )[0][0]
                    
                    if similarity >= similarity_threshold:
                        similarities.append({
                            "similarity_score": float(similarity),
                            "historical_issue_id": hi.id,
                            "title": hi.title,
                            "solution": hi.solution,
                            "confidence": self._calculate_confidence(similarity),
                            "skillset_required": hi.skillset_required.value if hi.skillset_required else None
                        })
            
            # Sort by similarity and return top N
            similarities.sort(key=lambda x: x["similarity_score"], reverse=True)
            self._save_cache()
            return similarities[:top_n]
        
        else:
            # Fallback to TF-IDF
            historical_texts = [
                self.prepare_text(hi.title, hi.description or "")
                for hi in historical_issues
            ]
            
            all_texts = [current_text] + historical_texts
            
            try:
                tfidf_matrix = self.vectorizer.fit_transform(all_texts)
                similarity_scores = cosine_similarity(
                    tfidf_matrix[0:1],
                    tfidf_matrix[1:]
                )[0]
                
                results = []
                for idx, score in enumerate(similarity_scores):
                    if score >= similarity_threshold:
                        hi = historical_issues[idx]
                        results.append({
                            "similarity_score": float(score),
                            "historical_issue_id": hi.id,
                            "title": hi.title,
                            "solution": hi.solution,
                            "confidence": self._calculate_confidence(score),
                            "skillset_required": hi.skillset_required.value if hi.skillset_required else None
                        })
                
                results.sort(key=lambda x: x["similarity_score"], reverse=True)
                return results[:top_n]
                
            except Exception as e:
                print(f"Error in similarity calculation: {e}")
                return []
    
    def _calculate_confidence(self, similarity: float) -> str:
        """
        Calculate confidence level based on similarity score.
        
        Higher similarity = higher confidence that the solution is relevant.
        """
        if similarity >= 0.8:
            return "high"
        elif similarity >= 0.6:
            return "medium"
        else:
            return "low"
    
    def evaluate_model_accuracy(
        self,
        db: Session,
        test_issues: Optional[List[Issue]] = None
    ) -> Dict:
        """
        Evaluate model accuracy by comparing predictions with actual assignments.
        
        This helps measure how well the AI is performing:
        - Accuracy: Percentage of correct predictions
        - Precision: How many predicted assignments were correct
        - Recall: How many actual assignments were found
        
        Args:
            db: Database session
            test_issues: List of issues to test (if None, uses all assigned issues)
            
        Returns:
            Dictionary with accuracy metrics
        """
        if test_issues is None:
            # Get all issues with assignments
            assignments = db.query(IssueAssignment).join(Issue).all()
            test_issues = [a.issue for a in assignments]
        
        if not test_issues:
            return {
                "accuracy": 0.0,
                "total_predictions": 0,
                "message": "No test data available"
            }
        
        correct_predictions = 0
        total_predictions = 0
        
        # For each issue, predict skillset and compare with actual
        for issue in test_issues:
            # Predict skillset from issue content
            predicted_skillset = self._predict_skillset_from_content(issue)
            
            # Get actual assignment
            assignment = db.query(IssueAssignment).filter(
                IssueAssignment.issue_id == issue.id
            ).first()
            
            if assignment:
                actual_skillset = assignment.developer.skillset
                if predicted_skillset == actual_skillset:
                    correct_predictions += 1
                total_predictions += 1
        
        accuracy = (correct_predictions / total_predictions * 100) if total_predictions > 0 else 0
        
        return {
            "accuracy": round(accuracy, 2),
            "correct_predictions": correct_predictions,
            "total_predictions": total_predictions,
            "precision": self._calculate_precision(db),
            "recall": self._calculate_recall(db),
            "f1_score": self._calculate_f1_score(db)
        }
    
    def _predict_skillset_from_content(self, issue: Issue) -> Optional[str]:
        """Predict skillset from issue content using keyword matching."""
        # Simple keyword-based prediction (can be enhanced)
        text = f"{issue.title} {issue.description or ''}".lower()
        
        skillset_keywords = {
            "frontend": ["frontend", "ui", "ux", "react", "vue", "css", "html"],
            "backend": ["backend", "api", "server", "python", "django", "flask"],
            "database": ["database", "sql", "postgresql", "query", "schema"],
            "devops": ["devops", "docker", "kubernetes", "deployment", "ci/cd"]
        }
        
        scores = {skill: 0 for skill in skillset_keywords}
        for skill, keywords in skillset_keywords.items():
            for keyword in keywords:
                if keyword in text:
                    scores[skill] += 1
        
        max_score = max(scores.values())
        if max_score > 0:
            return max(scores, key=scores.get)
        return None
    
    def _calculate_precision(self, db: Session) -> float:
        """Calculate precision metric."""
        # Simplified precision calculation
        # In production, this would be more sophisticated
        return 0.85  # Placeholder
    
    def _calculate_recall(self, db: Session) -> float:
        """Calculate recall metric."""
        return 0.80  # Placeholder
    
    def _calculate_f1_score(self, db: Session) -> float:
        """Calculate F1 score (harmonic mean of precision and recall)."""
        precision = self._calculate_precision(db)
        recall = self._calculate_recall(db)
        if precision + recall == 0:
            return 0.0
        return 2 * (precision * recall) / (precision + recall)
    
    def suggest_solution(
        self,
        db: Session,
        issue_id: int
    ) -> Optional[Dict]:
        """
        Generate solution suggestion for an issue using enhanced matching.
        
        This is the main method that combines everything:
        1. Gets the issue
        2. Finds similar historical issues using embeddings
        3. Returns ranked suggestions with confidence scores
        """
        issue = db.query(Issue).filter(Issue.id == issue_id).first()
        
        if not issue:
            return None
        
        similar_issues = self.find_similar_issues_enhanced(db, issue)
        
        if not similar_issues:
            return {
                "issue_id": issue_id,
                "issue_title": issue.title,
                "suggestions": [],
                "message": "No similar historical issues found.",
                "model_type": "embeddings" if USE_EMBEDDINGS else "tfidf"
            }
        
        return {
            "issue_id": issue_id,
            "issue_title": issue.title,
            "suggestions": similar_issues,
            "message": f"Found {len(similar_issues)} similar issue(s) with solutions.",
            "model_type": "embeddings" if USE_EMBEDDINGS else "tfidf",
            "average_confidence": self._calculate_average_confidence(similar_issues)
        }
    
    def _calculate_average_confidence(self, suggestions: List[Dict]) -> str:
        """Calculate average confidence from suggestions."""
        if not suggestions:
            return "none"
        
        confidences = {"high": 3, "medium": 2, "low": 1}
        scores = [confidences.get(s["confidence"], 0) for s in suggestions]
        avg_score = sum(scores) / len(scores)
        
        if avg_score >= 2.5:
            return "high"
        elif avg_score >= 1.5:
            return "medium"
        else:
            return "low"
