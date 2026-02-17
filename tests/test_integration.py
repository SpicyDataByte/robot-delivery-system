"""
Integration tests demonstrating system-level interactions.
Demonstrates: Integration Testing - Testing how services work together.
"""
import pytest
from datetime import datetime
from robot.components import Battery, GPSModule, LocalStorage, NetworkClient
from robot.robot import Robot
from orchestrator.service import FleetOrchestrator
from pipeline.stream_processor import StreamProcessor, log_alert_handler
from pipeline.batch_processor import BatchProcessor, DataQualityChecker
from shared.schemas import TelemetryV2, DeliveryTask, Alert


class TestRobotToOrchestratorIntegration:
    """Integration tests: Robot <-> Orchestrator communication"""
    
    def test_end_to_end_telemetry_flow(self):
        """Test complete telemetry flow from robot to orchestrator"""
        # Setup orchestrator
        orchestrator = FleetOrchestrator()
        
        # Setup robot
        battery = Battery(initial_level=100.0)
        gps = GPSModule(lat=37.7749, lon=-122.4194)
        storage = LocalStorage()
        network = NetworkClient("http://orchestrator:8000", storage)
        robot = Robot("ROBOT-0001", battery, gps, storage, network)
        
        # Robot sends telemetry
        robot.send_telemetry()
        
        # Verify orchestrator would receive it (in real system via HTTP)
        telemetry = TelemetryV2(
            robot_id="ROBOT-0001",
            timestamp=datetime.now(),
            battery_level=100.0,
            latitude=37.7749,
            longitude=-122.4194,
            status="idle"
        )
        
        status_code, message = orchestrator.receive_telemetry(telemetry)
        assert status_code == 200
        
        # Verify robot appears in fleet status
        fleet_status = orchestrator.get_fleet_status()
        assert fleet_status["total_robots"] == 1
    
    def test_task_assignment_workflow(self):
        """Test complete task assignment workflow"""
        orchestrator = FleetOrchestrator()
        
        battery = Battery(initial_level=100.0)
        gps = GPSModule()
        storage = LocalStorage()
        network = NetworkClient("http://orchestrator:8000", storage)
        robot = Robot("ROBOT-0001", battery, gps, storage, network)
        
        # Register robot
        telemetry = TelemetryV2(
            robot_id="ROBOT-0001",
            timestamp=datetime.now(),
            battery_level=100.0,
            latitude=37.7749,
            longitude=-122.4194,
            status="idle"
        )
        orchestrator.receive_telemetry(telemetry)
        
        # Assign task
        task = DeliveryTask(
            task_id="TASK-ABC123XY",
            robot_id="ROBOT-0001",
            pickup_lat=37.7749,
            pickup_lon=-122.4194,
            dropoff_lat=37.8044,
            dropoff_lon=-122.2712,
            priority=3,
            idempotency_key="workflow-test-123"
        )
        
        status_code, message, result = orchestrator.assign_task(task)
        assert status_code == 200
        
        # Robot accepts task
        task_accepted = robot.assign_task(task)
        assert task_accepted is True


class TestStreamPipelineIntegration:
    """Integration tests: Telemetry -> Stream Processing -> Alerts"""
    
    def test_alert_generation_pipeline(self):
        """Test stream processing generates alerts from telemetry"""
        stream_processor = StreamProcessor()
        alerts_received = []
        
        def test_handler(alert: Alert):
            alerts_received.append(alert)
        
        stream_processor.register_handler(test_handler)
        
        # Low battery telemetry should generate alert
        telemetry = TelemetryV2(
            robot_id="ROBOT-0001",
            timestamp=datetime.now(),
            battery_level=15.0,  # Low battery
            latitude=37.7749,
            longitude=-122.4194,
            status="delivering"
        )
        
        alerts = stream_processor.process_event(telemetry)
        
        assert len(alerts) > 0
        assert any(a.alert_type == "low_battery" for a in alerts)
        assert len(alerts_received) > 0  # Handler was called


class TestBatchPipelineIntegration:
    """Integration tests: Batch processing workflow"""
    
    def test_batch_processing_with_quality_checks(self):
        """Test batch processing with valid data"""
        batch_processor = BatchProcessor(batch_interval_minutes=60)
        quality_checker = DataQualityChecker()
        
        # Create batch with valid data (Pydantic validates at creation)
        telemetry_batch = [
            TelemetryV2(
                robot_id="ROBOT-0001",
                timestamp=datetime.now(),
                battery_level=85.0,
                latitude=37.7749,
                longitude=-122.4194,
                status="idle"
            ),
            TelemetryV2(
                robot_id="ROBOT-0002",
                timestamp=datetime.now(),
                battery_level=95.0,
                latitude=37.7749,
                longitude=-122.4194,
                status="delivering"
            ),
        ]
        
        # Validate quality (should all be valid since Pydantic already validated)
        valid, invalid = quality_checker.validate_batch(telemetry_batch)
        
        assert len(valid) == 2
        assert len(invalid) == 0
        
        # Process valid data
        results = batch_processor.process_batch(valid)
        
        assert results["batch_size"] == 2
        assert results["robots_analyzed"] == 2
    
    def test_pydantic_prevents_bad_data_at_creation(self):
        """Test that Pydantic prevents bad data from being created"""
        from pydantic import ValidationError
        
        # Pydantic should reject invalid battery level at creation
        with pytest.raises(ValidationError):
            TelemetryV2(
                robot_id="ROBOT-0002",
                timestamp=datetime.now(),
                battery_level=150.0,  # Invalid - over 100!
                latitude=37.7749,
                longitude=-122.4194,
                status="delivering"
            )


class TestContractTesting:
    """
    Contract tests: Ensure API schemas don't break compatibility.
    Demonstrates: Contract Testing - Schema validation.
    """
    
    def test_telemetry_v1_schema_compatibility(self):
        """Test that TelemetryV1 schema is validated correctly"""
        from shared.schemas import TelemetryV1
        
        # Valid V1 telemetry
        telemetry_data = {
            "version": "1.0",
            "robot_id": "ROBOT-0001",
            "timestamp": datetime.now(),
            "battery_level": 85.0,
            "latitude": 37.7749,
            "longitude": -122.4194,
            "status": "idle"
        }
        
        telemetry = TelemetryV1(**telemetry_data)
        assert telemetry.version == "1.0"
    
    def test_telemetry_v2_backwards_compatible(self):
        """Test that TelemetryV2 is backwards compatible with V1"""
        # V2 should accept V1 data (new fields are optional)
        telemetry_data = {
            "version": "2.0",
            "robot_id": "ROBOT-0001",
            "timestamp": datetime.now(),
            "battery_level": 85.0,
            "latitude": 37.7749,
            "longitude": -122.4194,
            "status": "idle"
        }
        
        telemetry = TelemetryV2(**telemetry_data)
        assert telemetry.version == "2.0"
        assert telemetry.load_weight_kg is None  # Optional field
    
    def test_schema_validation_prevents_bad_data(self):
        """Test that schema validation catches invalid data at edge"""
        from pydantic import ValidationError
        
        # Invalid robot_id format
        with pytest.raises(ValidationError):
            TelemetryV2(
                robot_id="INVALID",  # Should match ROBOT-\d{4}
                timestamp=datetime.now(),
                battery_level=85.0,
                latitude=37.7749,
                longitude=-122.4194,
                status="idle"
            )
        
        # Invalid battery level
        with pytest.raises(ValidationError):
            TelemetryV2(
                robot_id="ROBOT-0001",
                timestamp=datetime.now(),
                battery_level=150.0,  # Must be 0-100
                latitude=37.7749,
                longitude=-122.4194,
                status="idle"
            )
