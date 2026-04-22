"""
Redis caching layer for performance optimization.
Caches frequently accessed data to reduce database queries and API calls.
"""
import json
import hashlib
from typing import Optional, Any, Callable
from functools import wraps
import os

# Try to import redis, use in-memory fallback if not available
try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    print("Warning: redis not installed. Using in-memory cache fallback.")


class CacheManager:
    """
    Cache manager for storing and retrieving cached data.
    
    Why caching matters:
    - Reduces database load (fewer queries)
    - Faster response times (memory is faster than disk)
    - Reduces API calls to GitHub
    - Better user experience
    """
    
    def __init__(self):
        """Initialize cache connection."""
        if REDIS_AVAILABLE:
            try:
                # Connect to Redis (configure via environment variable)
                redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
                self.client = redis.from_url(redis_url, decode_responses=True)
                self.client.ping()  # Test connection
                self.use_redis = True
                print("Connected to Redis cache")
            except Exception as e:
                print(f"Redis connection failed: {e}. Using in-memory cache.")
                self.use_redis = False
                self.memory_cache = {}
        else:
            self.use_redis = False
            self.memory_cache = {}
    
    def _generate_key(self, prefix: str, *args, **kwargs) -> str:
        """Generate a unique cache key from arguments."""
        key_data = f"{prefix}:{str(args)}:{str(sorted(kwargs.items()))}"
        key_hash = hashlib.md5(key_data.encode()).hexdigest()
        return f"{prefix}:{key_hash}"
    
    def get(self, key: str) -> Optional[Any]:
        """
        Get value from cache.
        
        Returns None if key doesn't exist or cache is unavailable.
        """
        try:
            if self.use_redis:
                value = self.client.get(key)
                if value:
                    return json.loads(value)
            else:
                return self.memory_cache.get(key)
        except Exception as e:
            print(f"Cache get error: {e}")
            return None
    
    def set(self, key: str, value: Any, expiration: int = 3600):
        """
        Store value in cache with expiration time.
        
        Args:
            key: Cache key
            value: Value to store (must be JSON serializable)
            expiration: Time in seconds before expiration (default: 1 hour)
        """
        try:
            if self.use_redis:
                self.client.setex(key, expiration, json.dumps(value, default=str))
            else:
                self.memory_cache[key] = value
        except Exception as e:
            print(f"Cache set error: {e}")
    
    def delete(self, key: str):
        """Delete a key from cache."""
        try:
            if self.use_redis:
                self.client.delete(key)
            else:
                self.memory_cache.pop(key, None)
        except Exception as e:
            print(f"Cache delete error: {e}")
    
    def clear_pattern(self, pattern: str):
        """Clear all keys matching a pattern."""
        try:
            if self.use_redis:
                keys = self.client.keys(pattern)
                if keys:
                    self.client.delete(*keys)
            else:
                # For memory cache, filter keys
                keys_to_delete = [k for k in self.memory_cache.keys() if pattern in k]
                for key in keys_to_delete:
                    del self.memory_cache[key]
        except Exception as e:
            print(f"Cache clear error: {e}")


# Global cache instance
cache_manager = CacheManager()


def cache_result(prefix: str = "cache", expiration: int = 3600):
    """
    Decorator to cache function results.
    
    Usage:
        @cache_result(prefix="issues", expiration=1800)
        async def get_issues():
            # This result will be cached for 30 minutes
            return expensive_operation()
    
    Why use decorators:
    - Clean code (no manual cache get/set)
    - Automatic cache key generation
    - Easy to add/remove caching
    """
    def decorator(func: Callable):
        import asyncio
        import inspect
        
        # Check if function is async
        is_async = asyncio.iscoroutinefunction(func) or inspect.iscoroutinefunction(func)
        
        if is_async:
            @wraps(func)
            async def async_wrapper(*args, **kwargs):
                # Generate cache key
                cache_key = cache_manager._generate_key(prefix, *args, **kwargs)
                
                # Try to get from cache
                cached = cache_manager.get(cache_key)
                if cached is not None:
                    return cached
                
                # Execute function
                result = await func(*args, **kwargs)
                
                # Store in cache
                cache_manager.set(cache_key, result, expiration)
                
                return result
            return async_wrapper
        else:
            @wraps(func)
            def sync_wrapper(*args, **kwargs):
                # Generate cache key
                cache_key = cache_manager._generate_key(prefix, *args, **kwargs)
                
                # Try to get from cache
                cached = cache_manager.get(cache_key)
                if cached is not None:
                    return cached
                
                # Execute function
                result = func(*args, **kwargs)
                
                # Store in cache
                cache_manager.set(cache_key, result, expiration)
                
                return result
            return sync_wrapper
    
    return decorator
