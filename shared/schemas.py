"""
Shared Pydantic schemas with versioning for schema evolution.
Demonstrates: Data Quality, Schema Evolution, DRY
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional, Literal
from datetime import datetime
from enum import Enum


class SchemaVersion(str, Enum):
    V1 = "1.0"
    V2 = "2.0"


class TelemetryV1(BaseModel):
    """Version 1.0 telemetry schema"""
    version: Literal["1.0"] = "1.0"
    robot_id: str = Field(..., pattern=r"^ROBOT-\d{4}$")
    timestamp: datetime
    battery_level: float = Field(..., ge=0.0, le=100.0)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    status: Literal["idle", "delivering", "charging", "error"]
    
    @field_validator('battery_level')
    @classmethod
    def validate_battery(cls, v):
        if v < 20.0:
            # Edge validation - don't waste bandwidth on bad data
            pass  # Still allow, but could log warning
        return v


class TelemetryV2(TelemetryV1):
    """Version 2.0 - Added load weight and speed"""
    version: Literal["2.0"] = "2.0"
    load_weight_kg: Optional[float] = Field(None, ge=0.0, le=50.0)
    speed_kmh: Optional[float] = Field(None, ge=0.0, le=25.0)


class DeliveryTask(BaseModel):
    """Delivery task assignment"""
    task_id: str = Field(..., pattern=r"^TASK-[A-Z0-9]{8}$")
    robot_id: str
    pickup_lat: float
    pickup_lon: float
    dropoff_lat: float
    dropoff_lon: float
    priority: int = Field(..., ge=1, le=5)
    idempotency_key: str  # Critical for idempotent operations


class TaskResult(BaseModel):
    """Result of task execution"""
    task_id: str
    robot_id: str
    success: bool
    completed_at: datetime
    idempotency_key: str  # Must match request


class Alert(BaseModel):
    """Real-time alert for stream processing"""
    robot_id: str
    alert_type: Literal["low_battery", "collision", "offline", "theft"]
    severity: Literal["low", "medium", "high", "critical"]
    timestamp: datetime
    metadata: dict = {}
