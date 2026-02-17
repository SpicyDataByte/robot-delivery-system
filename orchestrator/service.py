"""
Orchestrator service managing fleet of 2000 robots.
Demonstrates: Backpressure, Idempotency, SOLID principles
"""
from typing import Dict, Optional, List
from datetime import datetime
import logging
from collections import defaultdict
from .rate_limiter import TokenBucketRateLimiter, AdaptiveBackpressure
from shared.schemas import TelemetryV2, DeliveryTask, TaskResult

logger = logging.getLogger(__name__)


class TaskRegistry:
    """
    Single Responsibility: Track task idempotency.
    Demonstrates: Idempotency protection at service level.
    """
    def __init__(self):
        self._completed_tasks: Dict[str, TaskResult] = {}
    
    def is_duplicate(self, idempotency_key: str) -> bool:
        """Check if task was already processed"""
        return idempotency_key in self._completed_tasks
    
    def get_result(self, idempotency_key: str) -> Optional[TaskResult]:
        """Retrieve cached result for idempotent request"""
        return self._completed_tasks.get(idempotency_key)
    
    def record_completion(self, idempotency_key: str, result: TaskResult) -> None:
        """Record completed task"""
        self._completed_tasks[idempotency_key] = result

"""
For true dependency injection

1. Define an Interface (Protocol)
class RateLimiter(Protocol):
    def allow_request(self, robot_id: str) -> bool: ...

2. Inject it in __init__
class FleetOrchestrator:
    def __init__(self, rate_limiter: RateLimiter): 
        # NOW it is Dependency Injection. 
        # The Orchestrator doesn't care if it's TokenBucket, Redis, or a Mock.
        self._rate_limiter = rate_limiter
"""
class FleetOrchestrator:
    """
    Central orchestrator for fleet management.
    Demonstrates:
    - Backpressure (429 responses when overloaded)
    - Idempotency (duplicate detection)
    - Open/Closed (can extend with new features without modification)
    - Dependency Inversion (uses abstractions)
    """
    def __init__(
        self,
        max_robots: int = 2000, 
        rate_limit_per_robot: int = 10,  # requests per minute
    ):
        self._max_robots = max_robots
        
        # Dependency Injection - could be swapped with different implementations
        self._rate_limiter = TokenBucketRateLimiter(
            max_requests=rate_limit_per_robot,
            time_window_seconds=60
        )
        self._backpressure = AdaptiveBackpressure(target_cpu_percent=80.0)
        self._task_registry = TaskRegistry()
        
        # Fleet state
        self._robot_status: Dict[str, dict] = {}
        self._pending_tasks: List[DeliveryTask] = []
        self._telemetry_buffer: List[TelemetryV2] = []
    
    def receive_telemetry(self, telemetry: TelemetryV2) -> tuple[int, str]:
        """
        Receive telemetry from robot.
        Demonstrates: Backpressure with 429 responses.
        Returns: (status_code, message)
        """
        robot_id = telemetry.robot_id
        
        # Check rate limiting - Backpressure mechanism
        if not self._rate_limiter.allow_request(robot_id):
            logger.warning(f"Rate limit exceeded for {robot_id} - applying backpressure")
            return (429, "Too Many Requests - backpressure applied")
        
        # Check system load - Adaptive backpressure
        if self._backpressure.should_apply_backpressure():
            logger.warning("System overloaded - applying backpressure")
            return (503, "Service Unavailable - system overloaded")
        
        # Process telemetry
        self._telemetry_buffer.append(telemetry)
        self._robot_status[robot_id] = {
            "status": telemetry.status,
            "battery": telemetry.battery_level,
            "position": (telemetry.latitude, telemetry.longitude),
            "last_seen": telemetry.timestamp,
        }
        
        logger.debug(f"Received telemetry from {robot_id}")
        return (200, "OK")
    
    def assign_task(self, task: DeliveryTask) -> tuple[int, str, Optional[TaskResult]]:
        """
        Assign delivery task to robot.
        Demonstrates: Idempotency - returning cached result for duplicate requests.
        Returns: (status_code, message, result)
        """
        # Idempotency check - crucial for distributed systems
        if self._task_registry.is_duplicate(task.idempotency_key):
            cached_result = self._task_registry.get_result(task.idempotency_key)
            logger.info(f"Duplicate task detected: {task.task_id} - returning cached result")
            return (200, "OK (cached)", cached_result)
        
        # Check if robot exists and is available
        robot_status = self._robot_status.get(task.robot_id)
        if not robot_status:
            return (404, "Robot not found", None)
        
        if robot_status["status"] != "idle":
            return (409, "Robot not available", None)
        
        if robot_status["battery"] < 30.0:
            return (409, "Robot battery too low", None)
        
        # Assign task
        self._pending_tasks.append(task)
        logger.info(f"Assigned task {task.task_id} to robot {task.robot_id}")
        
        # Create result
        result = TaskResult(
            task_id=task.task_id,
            robot_id=task.robot_id,
            success=True,
            completed_at=datetime.now(),
            idempotency_key=task.idempotency_key,
        )
        
        # Record for idempotency
        self._task_registry.record_completion(task.idempotency_key, result)
        
        return (200, "OK", result)
    
    def get_fleet_status(self) -> dict:
        """
        Get fleet-wide statistics.
        Demonstrates: Observability data aggregation.
        """
        total_robots = len(self._robot_status)
        idle = sum(1 for s in self._robot_status.values() if s["status"] == "idle")
        delivering = sum(1 for s in self._robot_status.values() if s["status"] == "delivering")
        charging = sum(1 for s in self._robot_status.values() if s["status"] == "charging")
        errors = sum(1 for s in self._robot_status.values() if s["status"] == "error")
        
        avg_battery = sum(s["battery"] for s in self._robot_status.values()) / total_robots if total_robots > 0 else 0
        
        return {
            "total_robots": total_robots,
            "idle": idle,
            "delivering": delivering,
            "charging": charging,
            "errors": errors,
            "avg_battery": round(avg_battery, 2),
            "pending_tasks": len(self._pending_tasks),
        }
    
    def flush_telemetry_batch(self) -> List[TelemetryV2]:
        """
        Flush telemetry buffer for batch processing.
        Demonstrates: Batch processing pipeline integration.
        """
        batch = self._telemetry_buffer.copy()
        self._telemetry_buffer.clear()
        logger.info(f"Flushed {len(batch)} telemetry records for batch processing")
        return batch
