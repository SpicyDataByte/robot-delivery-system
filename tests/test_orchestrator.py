"""
Unit tests for orchestrator service.
Demonstrates: Testing backpressure, idempotency, rate limiting.
"""
import pytest
from datetime import datetime
from orchestrator.service import FleetOrchestrator, TaskRegistry
from orchestrator.rate_limiter import TokenBucketRateLimiter
from shared.schemas import TelemetryV2, DeliveryTask


class TestTaskRegistry:
    """Unit tests for TaskRegistry (Idempotency)"""
    
    def test_idempotency_detection(self):
        """Test duplicate task detection"""
        registry = TaskRegistry()
        
        assert registry.is_duplicate("key1") is False
        
        from shared.schemas import TaskResult
        result = TaskResult(
            task_id="TASK-ABC123XY",
            robot_id="ROBOT-0001",
            success=True,
            completed_at=datetime.now(),
            idempotency_key="key1"
        )
        
        registry.record_completion("key1", result)
        assert registry.is_duplicate("key1") is True
    
    def test_cached_result_retrieval(self):
        """Test retrieving cached result for idempotent request"""
        registry = TaskRegistry()
        
        from shared.schemas import TaskResult
        result = TaskResult(
            task_id="TASK-ABC123XY",
            robot_id="ROBOT-0001",
            success=True,
            completed_at=datetime.now(),
            idempotency_key="key1"
        )
        
        registry.record_completion("key1", result)
        cached = registry.get_result("key1")
        
        assert cached is not None
        assert cached.task_id == "TASK-ABC123XY"


class TestTokenBucketRateLimiter:
    """Unit tests for Rate Limiter (Backpressure)"""
    
    def test_allows_requests_under_limit(self):
        """Test rate limiter allows requests under limit"""
        limiter = TokenBucketRateLimiter(max_requests=5, time_window_seconds=60)
        
        for i in range(5):
            assert limiter.allow_request("robot1") is True
    
    def test_blocks_requests_over_limit(self):
        """Test rate limiter blocks requests over limit (Backpressure)"""
        limiter = TokenBucketRateLimiter(max_requests=3, time_window_seconds=60)
        
        # First 3 should pass
        for i in range(3):
            assert limiter.allow_request("robot1") is True
        
        # 4th should trigger backpressure
        assert limiter.allow_request("robot1") is False
    
    def test_separate_buckets_per_client(self):
        """Test that different clients have separate rate limits"""
        limiter = TokenBucketRateLimiter(max_requests=2, time_window_seconds=60)
        
        assert limiter.allow_request("robot1") is True
        assert limiter.allow_request("robot2") is True
        assert limiter.allow_request("robot1") is True
        assert limiter.allow_request("robot2") is True


class TestFleetOrchestrator:
    """Unit tests for FleetOrchestrator"""
    
    def test_receive_telemetry_success(self):
        """Test successful telemetry reception"""
        orchestrator = FleetOrchestrator(max_robots=2000)
        
        telemetry = TelemetryV2(
            robot_id="ROBOT-0001",
            timestamp=datetime.now(),
            battery_level=85.0,
            latitude=37.7749,
            longitude=-122.4194,
            status="idle"
        )
        
        status_code, message = orchestrator.receive_telemetry(telemetry)
        assert status_code == 200
        assert message == "OK"
    
    def test_backpressure_on_rate_limit(self):
        """Test backpressure (429) when rate limit exceeded"""
        orchestrator = FleetOrchestrator(rate_limit_per_robot=2)
        
        telemetry = TelemetryV2(
            robot_id="ROBOT-0001",
            timestamp=datetime.now(),
            battery_level=85.0,
            latitude=37.7749,
            longitude=-122.4194,
            status="idle"
        )
        
        # First 2 should succeed
        orchestrator.receive_telemetry(telemetry)
        orchestrator.receive_telemetry(telemetry)
        
        # 3rd should return 429 (backpressure)
        status_code, message = orchestrator.receive_telemetry(telemetry)
        assert status_code == 429
        assert "backpressure" in message.lower()
    
    def test_task_assignment_idempotency(self):
        """Test idempotent task assignment"""
        orchestrator = FleetOrchestrator()
        
        # Register robot first
        telemetry = TelemetryV2(
            robot_id="ROBOT-0001",
            timestamp=datetime.now(),
            battery_level=85.0,
            latitude=37.7749,
            longitude=-122.4194,
            status="idle"
        )
        orchestrator.receive_telemetry(telemetry)
        
        task = DeliveryTask(
            task_id="TASK-ABC123XY",
            robot_id="ROBOT-0001",
            pickup_lat=37.7749,
            pickup_lon=-122.4194,
            dropoff_lat=37.8044,
            dropoff_lon=-122.2712,
            priority=3,
            idempotency_key="unique-key-789"
        )
        
        # First assignment
        status1, msg1, result1 = orchestrator.assign_task(task)
        assert status1 == 200
        assert result1 is not None
        
        # Second assignment with same idempotency key
        status2, msg2, result2 = orchestrator.assign_task(task)
        assert status2 == 200
        assert "cached" in msg2.lower()
        assert result2.task_id == result1.task_id
    
    def test_fleet_status_aggregation(self):
        """Test fleet status aggregation"""
        orchestrator = FleetOrchestrator()
        
        # Add some robots
        for i in range(5):
            telemetry = TelemetryV2(
                robot_id=f"ROBOT-000{i}",
                timestamp=datetime.now(),
                battery_level=80.0,
                latitude=37.7749,
                longitude=-122.4194,
                status="idle" if i < 3 else "delivering"
            )
            orchestrator.receive_telemetry(telemetry)
        
        status = orchestrator.get_fleet_status()
        
        assert status["total_robots"] == 5
        assert status["idle"] == 3
        assert status["delivering"] == 2
        assert status["avg_battery"] == 80.0
