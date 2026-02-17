"""
Rate limiter for backpressure management.
Demonstrates: Backpressure, Single Responsibility
"""
from collections import defaultdict
from datetime import datetime, timedelta
from threading import Lock
from typing import Dict


class TokenBucketRateLimiter:
    """
    Token bucket algorithm for rate limiting.
    Single Responsibility: Rate limiting only.
    Demonstrates: Backpressure mechanism.
    """
    def __init__(self, max_requests: int, time_window_seconds: int):
        self._max_requests = max_requests
        self._window = timedelta(seconds=time_window_seconds)
        self._buckets: Dict[str, list[datetime]] = defaultdict(list)
        self._lock = Lock()
    
    def allow_request(self, client_id: str) -> bool:
        """
        Check if request is allowed based on rate limit.
        Returns: True if allowed, False if backpressure should be applied.
        """
        with self._lock:
            now = datetime.now()
            bucket = self._buckets[client_id]
            
            # Remove old requests outside time window
            cutoff = now - self._window

            # Prefer explicit loop over list comprehension for clarity
            # bucket[:] = [req_time for req_time in bucket if req_time > cutoff]
            fresh_timestamps = []
            for req_time in bucket:
                if req_time > cutoff:
                    fresh_timestamps.append(req_time)

            # Replace bucket contents in-place to keep references valid
            bucket[:] = fresh_timestamps
            
            # Check if under limit
            if len(bucket) < self._max_requests:
                bucket.append(now)
                return True
            
            # Backpressure - over limit
            return False
    
    def get_current_rate(self, client_id: str) -> int:
        """Get current request count for observability"""
        with self._lock:
            return len(self._buckets.get(client_id, []))


class AdaptiveBackpressure:
    """
    Adaptive backpressure based on system load.
    Demonstrates: Advanced backpressure strategy.
    """
    def __init__(self, target_cpu_percent: float = 80.0):
        self._target_cpu = target_cpu_percent
        self._current_load = 0.0
        self._lock = Lock()
    
    def should_apply_backpressure(self) -> bool:
        """
        Determine if backpressure should be applied based on system metrics.
        In production, this would check actual CPU/memory.
        """
        with self._lock:
            return self._current_load > self._target_cpu
    
    def update_load(self, cpu_percent: float) -> None:
        """Update current system load"""
        with self._lock:
            self._current_load = cpu_percent
