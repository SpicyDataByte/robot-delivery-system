"""
Unit tests for robot components.
Demonstrates: Unit Testing - Testing individual components in isolation.
"""
import pytest
from datetime import datetime
from robot.components import Battery, GPSModule, LocalStorage, NetworkClient
from robot.robot import Robot
from shared.schemas import DeliveryTask


class TestBattery:
    """Unit tests for Battery component"""
    
    def test_initial_level(self):
        """Test battery initialization"""
        battery = Battery(initial_level=80.0)
        assert battery.get_level() == 80.0
    
    def test_discharge(self):
        """Test battery discharge"""
        battery = Battery(initial_level=100.0)
        battery.discharge(30.0)
        assert battery.get_level() == 70.0
    
    def test_critical_threshold(self):
        """Test critical battery detection"""
        battery = Battery(initial_level=15.0)
        assert battery.is_critical() is True
        
        battery = Battery(initial_level=50.0)
        assert battery.is_critical() is False
    
    def test_cannot_discharge_below_zero(self):
        """Test battery cannot go negative"""
        battery = Battery(initial_level=10.0)
        battery.discharge(20.0)
        assert battery.get_level() == 0.0


class TestGPSModule:
    """Unit tests for GPS component"""
    
    def test_initial_position(self):
        """Test GPS initialization"""
        gps = GPSModule(lat=37.7749, lon=-122.4194)
        lat, lon = gps.get_position()
        assert lat == 37.7749
        assert lon == -122.4194
    
    def test_update_position(self):
        """Test GPS position update"""
        gps = GPSModule()
        gps.update_position(40.7128, -74.0060)
        lat, lon = gps.get_position()
        assert lat == 40.7128
        assert lon == -74.0060


class TestLocalStorage:
    """Unit tests for LocalStorage (Store-and-Forward)"""
    
    def test_store_and_retrieve(self):
        """Test store and retrieve functionality"""
        storage = LocalStorage()
        data = {"test": "data", "timestamp": datetime.now().isoformat()}
        
        storage.store("key1", data)
        pending = storage.retrieve_pending()
        
        assert len(pending) == 1
        assert pending[0]["test"] == "data"
    
    def test_clear_stored_data(self):
        """Test clearing stored data"""
        storage = LocalStorage()
        storage.store("key1", {"data": 1})
        storage.store("key2", {"data": 2})
        
        storage.clear("key1")
        pending = storage.retrieve_pending()
        
        assert len(pending) == 1


class TestRobot:
    """Unit tests for Robot class"""
    
    def test_robot_composition(self):
        """Test that Robot uses composition (HAS components)"""
        battery = Battery(initial_level=100.0)
        gps = GPSModule()
        storage = LocalStorage()
        network = NetworkClient("http://localhost", storage)
        
        robot = Robot("ROBOT-0001", battery, gps, storage, network)
        
        # Verify robot has injected dependencies
        assert robot.robot_id == "ROBOT-0001"
        assert robot._battery is battery
        assert robot._gps is gps
    
    def test_task_assignment_idempotency(self):
        """Test idempotent task assignment"""
        battery = Battery(initial_level=100.0)
        gps = GPSModule()
        storage = LocalStorage()
        network = NetworkClient("http://localhost", storage)
        robot = Robot("ROBOT-0001", battery, gps, storage, network)
        
        task = DeliveryTask(
            task_id="TASK-ABC123XY",
            robot_id="ROBOT-0001",
            pickup_lat=37.7749,
            pickup_lon=-122.4194,
            dropoff_lat=37.8044,
            dropoff_lon=-122.2712,
            priority=3,
            idempotency_key="unique-key-123"
        )
        
        # First assignment should succeed
        result1 = robot.assign_task(task)
        assert result1 is True
        
        # Second assignment with same key should be idempotent
        result2 = robot.assign_task(task)
        assert result2 is True
    
    def test_degradation_low_battery(self):
        """Test degradation strategy when battery is critical"""
        battery = Battery(initial_level=15.0)  # Critical level
        gps = GPSModule()
        storage = LocalStorage()
        network = NetworkClient("http://localhost", storage)
        robot = Robot("ROBOT-0001", battery, gps, storage, network)
        
        task = DeliveryTask(
            task_id="TASK-ABC123XY",
            robot_id="ROBOT-0001",
            pickup_lat=37.7749,
            pickup_lon=-122.4194,
            dropoff_lat=37.8044,
            dropoff_lon=-122.2712,
            priority=3,
            idempotency_key="unique-key-456"
        )
        
        # Should refuse task due to low battery (degradation)
        result = robot.assign_task(task)
        assert result is False
