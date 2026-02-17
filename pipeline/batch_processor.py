"""
Batch processor for analytics and reporting.
Demonstrates: Batch processing, high throughput data aggregation.
Batch: Periodic, high throughput, easier to manage.
"""
from typing import List, Dict
from datetime import datetime, timedelta
from collections import defaultdict
import logging
from shared.schemas import TelemetryV2

logger = logging.getLogger(__name__)


class BatchProcessor:
    """
    Batch processor for periodic analytics.
    Demonstrates:
    - Batch Processing (high throughput)
    - Data aggregation and analytics
    - Single Responsibility (analytics computation)
    Use Case: Daily reports, trend analysis, optimization
    """
    def __init__(self, batch_interval_minutes: int = 60):
        self._batch_interval = timedelta(minutes=batch_interval_minutes)
        self._last_batch_time = datetime.now()
    
    def should_process_batch(self) -> bool:
        """Check if it's time to process batch"""
        return datetime.now() - self._last_batch_time >= self._batch_interval
    
    def process_batch(self, telemetry_batch: List[TelemetryV2]) -> Dict[str, any]:
        """
        Process batch of telemetry for analytics.
        In production, this would load to BigQuery/Data Warehouse.
        Returns: Analytics results
        """
        if not telemetry_batch:
            return {}
        
        logger.info(f"Processing batch of {len(telemetry_batch)} telemetry records")
        
        # Aggregate by robot
        robot_metrics = defaultdict(lambda: {
            "total_readings": 0,
            "avg_battery": 0.0,
            "min_battery": 100.0,
            "distance_traveled": 0.0,
            "time_delivering": 0,
            "time_idle": 0,
            "time_charging": 0,
        })
        
        for telemetry in telemetry_batch:
            rid = telemetry.robot_id
            metrics = robot_metrics[rid]
            
            metrics["total_readings"] += 1
            metrics["avg_battery"] += telemetry.battery_level
            metrics["min_battery"] = min(metrics["min_battery"], telemetry.battery_level)
            
            # Count status time (simplified)
            if telemetry.status == "delivering":
                metrics["time_delivering"] += 1
            elif telemetry.status == "idle":
                metrics["time_idle"] += 1
            elif telemetry.status == "charging":
                metrics["time_charging"] += 1
        
        # Calculate averages
        for rid, metrics in robot_metrics.items():
            if metrics["total_readings"] > 0:
                metrics["avg_battery"] /= metrics["total_readings"]
                metrics["avg_battery"] = round(metrics["avg_battery"], 2)
        
        # Fleet-wide analytics
        fleet_analytics = self._compute_fleet_analytics(robot_metrics)
        
        # Save to data warehouse (simulated)
        self._save_to_warehouse(robot_metrics, fleet_analytics)
        
        self._last_batch_time = datetime.now()
        logger.info("Batch processing completed")
        
        return {
            "batch_size": len(telemetry_batch),
            "robots_analyzed": len(robot_metrics),
            "fleet_analytics": fleet_analytics,
        }
    
    def _compute_fleet_analytics(self, robot_metrics: Dict) -> Dict:
        """Compute fleet-wide analytics"""
        total_robots = len(robot_metrics)
        
        if total_robots == 0:
            return {}
        
        avg_fleet_battery = sum(m["avg_battery"] for m in robot_metrics.values()) / total_robots
        low_battery_robots = sum(1 for m in robot_metrics.values() if m["min_battery"] < 20.0)
        utilization = sum(m["time_delivering"] for m in robot_metrics.values()) / sum(
            m["total_readings"] for m in robot_metrics.values()
        ) * 100 if sum(m["total_readings"] for m in robot_metrics.values()) > 0 else 0
        
        return {
            "fleet_size": total_robots,
            "avg_battery": round(avg_fleet_battery, 2),
            "low_battery_count": low_battery_robots,
            "utilization_percent": round(utilization, 2),
        }
    
    def _save_to_warehouse(self, robot_metrics: Dict, fleet_analytics: Dict) -> None:
        """
        Save analytics to data warehouse.
        In production: BigQuery, Snowflake, Redshift.
        Demonstrates: Data warehouse integration for batch analytics.
        """
        logger.info("Saving analytics to data warehouse...")
        # Simulated - in production:
        # bigquery_client.insert_rows(table_id, rows)
        # or: df.to_gbq(destination_table, project_id)
        logger.info(f"Fleet analytics: {fleet_analytics}")


class DataQualityChecker:
    """
    Data quality validation for batch processing.
    Demonstrates: Data Quality & Governance
    """
    def validate_batch(self, telemetry_batch: List[TelemetryV2]) -> tuple[List[TelemetryV2], List[dict]]:
        """
        Validate data quality before processing.
        Returns: (valid_records, invalid_records)
        """
        valid = []
        invalid = []
        
        for telemetry in telemetry_batch:
            issues = []
            
            # Check for data quality issues
            if telemetry.battery_level < 0 or telemetry.battery_level > 100:
                issues.append("Invalid battery level")
            
            if abs(telemetry.latitude) > 90 or abs(telemetry.longitude) > 180:
                issues.append("Invalid GPS coordinates")
            
            if hasattr(telemetry, 'speed_kmh') and telemetry.speed_kmh and telemetry.speed_kmh < 0:
                issues.append("Invalid speed")
            
            if issues:
                invalid.append({
                    "robot_id": telemetry.robot_id,
                    "timestamp": telemetry.timestamp,
                    "issues": issues,
                })
            else:
                valid.append(telemetry)
        
        if invalid:
            logger.warning(f"Data quality issues found in {len(invalid)} records")
        
        return valid, invalid
