"""
AI Analysis Service for GitHub Issue Similarity Matching.

This service uses sentence embeddings to find similar historical issues
and suggest solutions. Optimized for scalability with caching and batch processing.
"""
from typing import List, Dict, Optional
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
import os
import pickle
import hashlib

# Lazy import - will be imported when model is first used
USE_EMBEDDINGS = True
SentenceTransformer = None


# Configuration constants
SIMILARITY_THRESHOLD = 0.30
TOP_N_RESULTS = 3
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
CACHE_DIR = "embeddings_cache"
CACHE_FILE = os.path.join(CACHE_DIR, "issue_embeddings.pkl")


class AIAnalysisService:
    """
    AI Analysis Service for finding similar issues using sentence embeddings.
    
    Features:
    - Semantic similarity using sentence-transformers
    - Embedding caching for performance
    - Batch processing for scalability
    - Configurable similarity threshold
    """
    
    def __init__(self):
        """Initialize the AI analysis service with embedding model."""
        # Create cache directory if it doesn't exist
        os.makedirs(CACHE_DIR, exist_ok=True)
        
        # Lazy load model (only when needed)
        self.model = None
        self._model_loaded = False
        
        # Load cached embeddings
        self.embedding_cache = self._load_embedding_cache()
        print(f"Loaded {len(self.embedding_cache)} cached embeddings")
    
    def _ensure_model_loaded(self):
        """Lazy load the model only when needed."""
        global SentenceTransformer
        if not self._model_loaded:
            try:
                # Import only when needed to avoid DLL issues on Windows
                if SentenceTransformer is None:
                    from sentence_transformers import SentenceTransformer as ST
                    SentenceTransformer = ST
                print(f"Loading embedding model: {EMBEDDING_MODEL}")
                self.model = SentenceTransformer(EMBEDDING_MODEL)
                self._model_loaded = True
            except ImportError as e:
                raise ImportError(
                    "sentence-transformers is required. Install with: pip install sentence-transformers"
                ) from e
            except Exception as e:
                print(f"Warning: Could not load embedding model: {e}")
                print("The service will continue but AI suggestions may not work properly.")
                raise
    
    def _load_embedding_cache(self) -> Dict[str, np.ndarray]:
        """Load cached embeddings from disk."""
        if os.path.exists(CACHE_FILE):
            try:
                with open(CACHE_FILE, 'rb') as f:
                    return pickle.load(f)
            except Exception as e:
                print(f"Error loading embedding cache: {e}")
                return {}
        return {}
    
    def _save_embedding_cache(self):
        """Save embeddings cache to disk."""
        try:
            with open(CACHE_FILE, 'wb') as f:
                pickle.dump(self.embedding_cache, f)
        except Exception as e:
            print(f"Error saving embedding cache: {e}")
    
    def _generate_cache_key(self, text: str) -> str:
        """Generate a cache key for text."""
        # Use hash of text for cache key (handles long texts)
        text_hash = hashlib.md5(text.encode('utf-8')).hexdigest()
        return text_hash
    
    def _get_embedding(self, text: str) -> np.ndarray:
        """
        Get embedding for text, using cache if available.
        
        Args:
            text: Input text to embed
            
        Returns:
            NumPy array containing the embedding vector
        """
        # Ensure model is loaded
        self._ensure_model_loaded()
        
        cache_key = self._generate_cache_key(text)
        
        # Check cache first
        if cache_key in self.embedding_cache:
            return self.embedding_cache[cache_key]
        
        # Generate embedding
        embedding = self.model.encode(text, convert_to_numpy=True, show_progress_bar=False)
        
        # Cache it
        self.embedding_cache[cache_key] = embedding
        
        return embedding
    
    def _prepare_issue_text(self, title: str, description: Optional[str] = None) -> str:
        """
        Combine issue title and description into a single text string.
        
        Args:
            title: Issue title
            description: Issue description (optional)
            
        Returns:
            Combined text string
        """
        description = description or ""
        # Combine title and description with a space
        text = f"{title} {description}".strip()
        return text
    
    def find_similar_issues(
        self,
        new_issue: Dict,
        historical_issues: List[Dict],
        similarity_threshold: float = SIMILARITY_THRESHOLD,
        top_n: int = TOP_N_RESULTS
    ) -> List[Dict]:
        """
        Find similar issues using sentence embeddings and cosine similarity.
        
        This function:
        1. Combines title and description for both new and historical issues
        2. Generates embeddings using sentence-transformers
        3. Computes cosine similarity
        4. Filters by threshold (0.30)
        5. Returns top N results
        
        Args:
            new_issue: Dictionary with 'title' and 'description' keys
            historical_issues: List of dictionaries, each with 'id', 'title', 
                             'description', 'solution', and 'skillset_required'
            similarity_threshold: Minimum similarity score (default: 0.30)
            top_n: Number of top results to return (default: 3)
            
        Returns:
            List of similar issues with similarity scores, sorted by score (descending).
            Each item contains:
            - similarity_score: float
            - historical_issue_id: int
            - title: str
            - solution: str
            - skillset_required: Optional[str]
            
        Example:
            new_issue = {
                "title": "API authentication error",
                "description": "Users cannot login"
            }
            
            historical_issues = [
                {
                    "id": 1,
                    "title": "Login session expires",
                    "description": "Token lifetime too short",
                    "solution": "Increase JWT expiry",
                    "skillset_required": "backend"
                }
            ]
            
            results = service.find_similar_issues(new_issue, historical_issues)
        """
        if not historical_issues:
            return []
        
        # Prepare text for new issue (combine title + description)
        new_issue_text = self._prepare_issue_text(
            new_issue.get("title", ""),
            new_issue.get("description")
        )
        
        if not new_issue_text.strip():
            return []
        
        # Generate embedding for new issue
        new_embedding = self._get_embedding(new_issue_text)
        
        # Prepare texts and generate embeddings for historical issues (batch processing)
        historical_texts = []
        for hi in historical_issues:
            text = self._prepare_issue_text(
                hi.get("title", ""),
                hi.get("description")
            )
            historical_texts.append(text)
        
        # Batch generate embeddings for all historical issues (optimized)
        historical_embeddings = []
        for text in historical_texts:
            embedding = self._get_embedding(text)
            historical_embeddings.append(embedding)
        
        # Convert to numpy array for efficient computation
        historical_embeddings_array = np.array(historical_embeddings)
        new_embedding_array = new_embedding.reshape(1, -1)
        
        # Compute cosine similarity (batch operation - optimized for scaling)
        similarity_scores = cosine_similarity(
            new_embedding_array,
            historical_embeddings_array
        )[0]
        
        # Filter by threshold and create results
        similar_issues = []
        for idx, score in enumerate(similarity_scores):
            if score >= similarity_threshold:
                hi = historical_issues[idx]
                similar_issues.append({
                    "similarity_score": float(score),
                    "historical_issue_id": hi.get("id"),
                    "title": hi.get("title", ""),
                    "solution": hi.get("solution", ""),
                    "skillset_required": hi.get("skillset_required")
                })
        
        # Sort by similarity score (descending) and return top N
        similar_issues.sort(key=lambda x: x["similarity_score"], reverse=True)
        
        # Save cache periodically (every 100 new embeddings)
        if len(self.embedding_cache) % 100 == 0:
            self._save_embedding_cache()
        
        return similar_issues[:top_n]
    
    def find_similar_issues_from_models(
        self,
        new_issue,
        historical_issues: List,
        similarity_threshold: float = SIMILARITY_THRESHOLD,
        top_n: int = TOP_N_RESULTS
    ) -> List[Dict]:
        """
        Find similar issues using SQLAlchemy model objects.
        
        This is a convenience method that converts model objects to dictionaries
        and calls find_similar_issues.
        
        Args:
            new_issue: Issue model object with 'title' and 'description' attributes
            historical_issues: List of HistoricalIssue model objects
            similarity_threshold: Minimum similarity score (default: 0.30)
            top_n: Number of top results to return (default: 3)
            
        Returns:
            List of similar issues with similarity scores
        """
        # Convert new issue to dict
        new_issue_dict = {
            "title": new_issue.title,
            "description": getattr(new_issue, 'description', None) or ""
        }
        
        # Convert historical issues to dicts
        historical_issues_dicts = []
        for hi in historical_issues:
            historical_issues_dicts.append({
                "id": hi.id,
                "title": hi.title,
                "description": getattr(hi, 'description', None) or "",
                "solution": hi.solution,
                "skillset_required": hi.skillset_required.value if hi.skillset_required else None
            })
        
        return self.find_similar_issues(
            new_issue_dict,
            historical_issues_dicts,
            similarity_threshold=similarity_threshold,
            top_n=top_n
        )
    
    def clear_cache(self):
        """Clear the embedding cache."""
        self.embedding_cache = {}
        if os.path.exists(CACHE_FILE):
            os.remove(CACHE_FILE)
        print("Embedding cache cleared")
