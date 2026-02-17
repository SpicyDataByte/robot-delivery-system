"""
Stream processor for real-time alerts.
Demonstrates: Stream processing, low-latency event handling.
Stream: Real-time, low latency, harder to manage.
"""
from typing import Callable, List
from datetime import datetime
import logging
from shared.schemas import TelemetryV2, Alert

logger = logging.getLogger(__name__)


class AlertRule:
    """Single Responsibility: Define alert conditions"""
    def __init__(self, name: str, condition: Callable[[TelemetryV2], bool], severity: str):
        self.name = name
        self.condition = condition
        self.severity = severity


class StreamProcessor:
    """
    Real-time stream processor for critical alerts.
    Demonstrates:
    - Stream Processing (low latency)
    - Event-driven architecture
    - Single Responsibility (alert detection)
    Use Case: Immediate response needed (collision alert, theft detection)
    """
    def __init__(self):
        self._alert_rules = self._initialize_rules()
        self._alert_handlers: List[Callable[[Alert], None]] = []
    
    def _initialize_rules(self) -> List[AlertRule]:
        """Define alert rules - Open/Closed principle (can add new rules)"""
        return [
            AlertRule(
                name="critical_battery",
                condition=lambda t: t.battery_level < 10.0,
                severity="critical"
            ),
            AlertRule(
                name="low_battery",
                condition=lambda t: t.battery_level < 20.0 and t.status != "charging",
                severity="high"
            ),
            AlertRule(
                name="gone_offline",
                condition=lambda t: (datetime.now() - t.timestamp).seconds > 300,
                severity="high"
            ),
            AlertRule(
                name="suspicious_speed",
                condition=lambda t: hasattr(t, 'speed_kmh') and t.speed_kmh and t.speed_kmh > 30.0,
                severity="medium"
            ),
        ]
    
    def register_handler(self, handler: Callable[[Alert], None]) -> None:
        """Register alert handler - Open/Closed principle"""
        self._alert_handlers.append(handler)
    
    def process_event(self, telemetry: TelemetryV2) -> List[Alert]:
        """
        Process telemetry event in real-time.
        Returns: List of generated alerts
        """
        alerts = []
        
        # Evaluate all rules
        for rule in self._alert_rules:
            try:
                if rule.condition(telemetry):
                    alert = Alert(
                        robot_id=telemetry.robot_id,
                        alert_type=rule.name,
                        severity=rule.severity,
                        timestamp=datetime.now(),
                        metadata={
                            "battery_level": telemetry.battery_level,
                            "status": telemetry.status,
                            "position": (telemetry.latitude, telemetry.longitude),
                        }
                    )
                    alerts.append(alert)
                    logger.warning(f"Alert generated: {rule.name} for {telemetry.robot_id}")
                    
                    # Trigger handlers immediately (real-time)
                    for handler in self._alert_handlers:
                        handler(alert)
            
            except Exception as e:
                logger.error(f"Error evaluating rule {rule.name}: {e}")
        
        return alerts
    
    def process_stream(self, telemetry_stream: List[TelemetryV2]) -> List[Alert]:
        """
        Process stream of telemetry events.
        In production, this would integrate with Apache Beam/Dataflow.
        """
        all_alerts = []
        for telemetry in telemetry_stream:
            alerts = self.process_event(telemetry)
            all_alerts.extend(alerts)
        
        return all_alerts


# Example alert handler
def log_alert_handler(alert: Alert) -> None:
    """Example handler: Log to monitoring system"""
    logger.critical(f"[ALERT] {alert.alert_type} - Robot {alert.robot_id} - Severity: {alert.severity}")


def sms_alert_handler(alert: Alert) -> None:
    """Example handler: Send SMS for critical alerts"""
    if alert.severity == "critical":
        logger.info(f"Sending SMS alert for {alert.robot_id}")
        # In production: integrate with Twilio/AWS SNS
