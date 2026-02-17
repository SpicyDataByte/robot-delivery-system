"""
Robot class demonstrating Composition over Inheritance.
The Robot HAS components, not IS a component.
Demonstrates: Composition, Dependency Inversion, Open/Closed Principle
"""
from datetime import datetime
from typing import Optional
import logging
from .components import PowerSource, LocationProvider, DataStore, NetworkClient
from shared.schemas import TelemetryV2, DeliveryTask, Alert

logger = logging.getLogger(__name__)


class Robot:
    """
    Robot uses composition - it HAS a Battery, GPS, Storage, Network Client.
    Demonstrates:
    - Composition over Inheritance
    - Dependency Inversion (depends on abstractions, not concrete classes)
    - Open/Closed (can add new sensors without modifying this class)
    """
    def __init__(
        self,
        robot_id: str,
        battery: PowerSource,
        gps: LocationProvider,
        storage: DataStore,
        network_client: NetworkClient,
    ):
        self.robot_id = robot_id
        # Dependency Injection - components injected, not created
        self._battery = battery
        self._gps = gps
        self._storage = storage
        self._network = network_client
        self._status = "idle"
        self._current_task: Optional[DeliveryTask] = None
        self._processed_tasks = set()  # For idempotency
        
    def send_telemetry(self) -> bool:
        """
        Collect and send telemetry data.
        Demonstrates: Data Quality validation at edge, Store-and-Forward
        """
        lat, lon = self._gps.get_position()
        battery_level = self._battery.get_level()
        
        # Create validated telemetry (Pydantic validates at edge)
        telemetry = TelemetryV2(
            robot_id=self.robot_id,
            timestamp=datetime.now(),
            battery_level=battery_level,
            latitude=lat,
            longitude=lon,
            status=self._status,
            load_weight_kg=15.5 if self._status == "delivering" else 0.0,
            speed_kmh=20.0 if self._status == "delivering" else 0.0,
        )
        
        # Check for critical conditions (Degradation Strategy)
        if self._battery.is_critical():
            self._handle_low_battery()
        
        # Send with store-and-forward
        success, error = self._network.send_telemetry(telemetry.model_dump())
        
        if not success:
            logger.warning(f"Telemetry send failed: {error}, stored locally")
        
        return success
    
    def assign_task(self, task: DeliveryTask) -> bool:
        """
        Accept delivery task with idempotency protection.
        Demonstrates: Idempotency (critical keyword)
        """
        # Idempotency check - prevent duplicate task execution
        if task.idempotency_key in self._processed_tasks:
            logger.info(f"Task {task.task_id} already processed (idempotent)")
            return True
        
        # Degradation Strategy - refuse if battery critical
        if self._battery.is_critical():
            logger.warning(f"Cannot accept task {task.task_id} - battery critical")
            return False
        
        self._current_task = task
        self._status = "delivering"
        self._processed_tasks.add(task.idempotency_key)
        logger.info(f"Accepted task {task.task_id}")
        return True
    
    def execute_task(self) -> bool:
        """
        Execute current delivery task.
        Demonstrates: Degradation Strategy
        """
        if not self._current_task:
            return False
        
        # Simulate task execution
        self._battery.discharge(5.0)
        
        # Degradation: If battery becomes critical mid-task, abort safely
        if self._battery.is_critical():
            logger.error("Battery critical during task - aborting")
            self._status = "error"
            return False
        
        self._status = "idle"
        logger.info(f"Completed task {self._current_task.task_id}")
        self._current_task = None
        return True
    
    def _handle_low_battery(self) -> None:
        """
        Degradation Strategy: Safe fallback when battery is critical.
        Generate alert for stream processing.
        """
        logger.critical(f"Robot {self.robot_id} - CRITICAL BATTERY")
        self._status = "charging"
        
        # Generate alert for stream processing pipeline
        alert = Alert(
            robot_id=self.robot_id,
            alert_type="low_battery",
            severity="critical",
            timestamp=datetime.now(),
            metadata={"battery_level": self._battery.get_level()}
        )
        # In real system, this would be sent to stream processor
        self._network.send_telemetry(alert.model_dump())
