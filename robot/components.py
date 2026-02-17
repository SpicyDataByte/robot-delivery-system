"""
Robot components demonstrating Composition over Inheritance.
Each component has a Single Responsibility (SOLID).
"""
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional, Dict
import json
import logging

logger = logging.getLogger(__name__)


# Interface Segregation - Small, specific interfaces
class PowerSource(ABC):
    """Interface for power-related components"""
    @abstractmethod
    def get_level(self) -> float:
        pass
    
    @abstractmethod
    def is_critical(self) -> bool:
        pass


class LocationProvider(ABC):
    """Interface for location services"""
    @abstractmethod
    def get_position(self) -> tuple[float, float]:
        pass


class DataStore(ABC):
    """Interface for local storage"""
    @abstractmethod
    def store(self, key: str, data: dict) -> None:
        pass
    
    @abstractmethod
    def retrieve_pending(self) -> list[dict]:
        pass
    
    @abstractmethod
    def clear(self, key: str) -> None:
        pass

class SolarBattery(PowerSource):
    """Solar-powered battery with different critical threshold"""
    def __init__(self, ):
        self._level = 100.0
        self._critical_threshold = 30.0 
        print("This has a SolarBattery")
    
    def get_level(self) -> float:
        return self._level
    
    def is_critical(self) -> bool:
        return self._level < self._critical_threshold

# Concrete Implementations
class Battery(PowerSource):
    """Single Responsibility: Battery monitoring only"""
    def __init__(self, initial_level: float = 100.0):
        self._level = initial_level
        self._critical_threshold = 20.0
        print("This has a regular Battery")
    
    def get_level(self) -> float:
        return self._level
    
    def is_critical(self) -> bool:
        return self._level < self._critical_threshold
    
    def discharge(self, amount: float) -> None:
        """Simulate battery discharge"""
        self._level = max(0.0, self._level - amount)
    
    def charge(self, amount: float) -> None:
        """Simulate charging"""
        self._level = min(100.0, self._level + amount)


class GPSModule(LocationProvider):
    """Single Responsibility: Location tracking only"""
    def __init__(self, lat: float = 37.7749, lon: float = -122.4194):
        self._latitude = lat
        self._longitude = lon
    
    def get_position(self) -> tuple[float, float]:
        return (self._latitude, self._longitude)
    
    def update_position(self, lat: float, lon: float) -> None:
        """Simulate movement"""
        self._latitude = lat
        self._longitude = lon


class LocalStorage(DataStore):
    """
    Single Responsibility: Store-and-Forward logic.
    Demonstrates: Store-and-Forward pattern for reliability.
    """
    def __init__(self, storage_path: str = "/tmp/robot_data"):
        self._storage_path = storage_path
        self._pending: Dict[str, dict] = {}
    
    def store(self, key: str, data: dict) -> None:
        """Store data locally when network is unavailable"""
        self._pending[key] = data
        logger.info(f"Stored data locally: {key}")
    
    def retrieve_pending(self) -> list[dict]:
        """Get all pending data for retry"""
        return list(self._pending.values())
    
    def clear(self, key: str) -> None:
        """Remove successfully uploaded data"""
        if key in self._pending:
            del self._pending[key]
            logger.debug(f"Cleared stored data: {key}")


class NetworkClient:
    """
    Single Responsibility: Network communication with retry logic.
    Demonstrates: Backpressure handling, Store-and-Forward.
    """
    def __init__(self, base_url: str, storage: DataStore):
        self._base_url = base_url
        self._storage = storage
        self._max_retries = 3
        self._backoff_delays = [1, 2, 4]  # Exponential backoff
    
    def send_telemetry(self, data: dict) -> tuple[bool, Optional[str]]:
        """
        Send telemetry with store-and-forward on failure.
        Returns: (success, error_message)
        """
        # Simulate network call (in real system, use httpx/requests)
        # This would call the orchestrator API
        logger.info(f"Sending telemetry to {self._base_url}")
        
        # Simulated response codes
        import random
        status_code = random.choice([200, 429, 500, 503])
        
        if status_code == 200:
            return (True, None)
        elif status_code == 429:
            # Backpressure - orchestrator is overloaded
            logger.warning("Received 429 - Orchestrator backpressure detected")
            key = f"telemetry_{datetime.now().timestamp()}"
            self._storage.store(key, data)
            return (False, "backpressure")
        else:
            # Network/server error - store for retry
            logger.error(f"Network error {status_code}")
            key = f"telemetry_{datetime.now().timestamp()}"
            self._storage.store(key, data)
            return (False, f"error_{status_code}")
    
    def retry_pending(self) -> int:
        """Retry all pending stored data"""
        pending = self._storage.retrieve_pending()
        success_count = 0
        for data in pending:
            success, _ = self.send_telemetry(data)
            if success:
                success_count += 1
        return success_count
