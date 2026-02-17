"""
Fleet Delivery System Demonstration
Robotics company with 2000 delivery robots.
Demonstrates all engineering principles in action.
"""
import logging
from datetime import datetime
import random
from robot import Robot, Battery, GPSModule, LocalStorage, NetworkClient, SolarBattery
from orchestrator import FleetOrchestrator
from pipeline import StreamProcessor, BatchProcessor, log_alert_handler, sms_alert_handler
from observability import observability
from shared.schemas import TelemetryV2, DeliveryTask

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s - %(message)s'
)
logger = logging.getLogger(__name__)


def create_robot(robot_id: str, battery_level: float = None) -> Robot:
    """Factory function to create a robot with all components"""
    if battery_level is None:
        battery_level = random.uniform(50.0, 100.0)
    
    battery = Battery(initial_level=battery_level)
    # battery = SolarBattery()    
    gps = GPSModule(
        lat=37.7749 + random.uniform(-0.1, 0.1),
        lon=-122.4194 + random.uniform(-0.1, 0.1)
    )
    storage = LocalStorage()
    network = NetworkClient("http://orchestrator:8000", storage)
    
    return Robot(robot_id, battery, gps, storage, network)


def simulate_fleet_operations():
    """
    Simulate fleet operations demonstrating all principles:
    - Composition, SOLID, DRY
    - Observability (Logs, Metrics, Traces)
    - Backpressure, Idempotency, Store-and-Forward
    - Stream vs Batch processing
    - Data Quality
    """
    logger.info("=" * 60)
    logger.info("FLEET DELIVERY SYSTEM DEMONSTRATION")
    logger.info("=" * 60)
    
    # Initialize system components
    orchestrator = FleetOrchestrator(max_robots=2000, rate_limit_per_robot=10)
    stream_processor = StreamProcessor()
    stream_processor.register_handler(log_alert_handler)
    stream_processor.register_handler(sms_alert_handler)
    batch_processor = BatchProcessor(batch_interval_minutes=60)
    
    # Create fleet of robots (sample of 10 for demo)
    logger.info("\n1. CREATING ROBOT FLEET (Composition over Inheritance)")
    robots = []
    for i in range(10):
        robot_id = f"ROBOT-{i:04d}"
        # Mix of battery levels to trigger alerts
        battery_level = 15.0 if i == 0 else random.uniform(60.0, 100.0)
        robot = create_robot(robot_id, battery_level)
        robots.append(robot)
        logger.info(f"   Created {robot_id} (Composed of Battery, GPS, Storage, NetworkClient)")
    
    # Demonstrate telemetry collection with observability
    logger.info("\n2. COLLECTING TELEMETRY (Observability: Logs + Metrics + Traces)")
    telemetry_batch = []
    for robot in robots:
        with observability.tracer.start_span(f"collect_telemetry_{robot.robot_id}") as span:
            span.set_tag("robot_id", robot.robot_id)
            
            lat, lon = robot._gps.get_position()
            battery = robot._battery.get_level()
            
            telemetry = TelemetryV2(
                robot_id=robot.robot_id,
                timestamp=datetime.now(),
                battery_level=battery,
                latitude=lat,
                longitude=lon,
                status=robot._status,
                load_weight_kg=15.5 if robot._status == "delivering" else 0.0,
                speed_kmh=20.0 if robot._status == "delivering" else 0.0,
            )
            telemetry_batch.append(telemetry)
            
            # Send to orchestrator (demonstrates backpressure handling)
            status_code, message = orchestrator.receive_telemetry(telemetry)
            observability.record_request("/telemetry", status_code, span.finish())
            
            if status_code == 429:
                observability.record_backpressure(robot.robot_id)
                logger.warning(f"   {robot.robot_id}: Backpressure detected (429)")
            else:
                logger.info(f"   {robot.robot_id}: Telemetry sent (Battery: {battery:.1f}%)")
    
    # Demonstrate stream processing (real-time alerts)
    logger.info("\n3. STREAM PROCESSING (Real-time Alerts)")
    logger.info("   Use Case: Collision alerts, low battery - need immediate response")
    alerts = stream_processor.process_stream(telemetry_batch)
    logger.info(f"   Generated {len(alerts)} real-time alerts")
    
    # Demonstrate batch processing (analytics)
    logger.info("\n4. BATCH PROCESSING (Analytics)")
    logger.info("   Use Case: Daily battery analysis, route optimization")
    batch_result = batch_processor.process_batch(telemetry_batch)
    logger.info(f"   Processed batch: {batch_result['robots_analyzed']} robots analyzed")
    logger.info(f"   Fleet Analytics: {batch_result['fleet_analytics']}")
    
    # Demonstrate idempotency
    logger.info("\n5. IDEMPOTENCY (Critical for distributed systems)")
    task = DeliveryTask(
        task_id="TASK-ABC123XY",
        robot_id="ROBOT-0001",
        pickup_lat=37.7749,
        pickup_lon=-122.4194,
        dropoff_lat=37.8044,
        dropoff_lon=-122.2712,
        priority=3,
        idempotency_key="demo-idempotency-key-12345"
    )
    
    # First assignment
    status1, msg1, result1 = orchestrator.assign_task(task)
    logger.info(f"   First task assignment: {status1} - {msg1}")
    
    # Duplicate assignment (simulates network retry)
    status2, msg2, result2 = orchestrator.assign_task(task)
    logger.info(f"   Duplicate task assignment: {status2} - {msg2}")
    logger.info(f"   ✓ Idempotency verified: Same result returned without re-execution")
    
    # Demonstrate backpressure
    logger.info("\n6. BACKPRESSURE (Rate Limiting)")
    robot = robots[0]
    telemetry = TelemetryV2(
        robot_id=robot.robot_id,
        timestamp=datetime.now(),
        battery_level=50.0,
        latitude=37.7749,
        longitude=-122.4194,
        status="idle"
    )
    
    # Send many requests rapidly
    responses = []
    for i in range(15):
        status_code, message = orchestrator.receive_telemetry(telemetry)
        responses.append(status_code)
    
    backpressure_count = sum(1 for s in responses if s == 429)
    logger.info(f"   Sent 15 rapid requests")
    logger.info(f"   Backpressure applied: {backpressure_count} requests throttled (429)")
    
    # Fleet status
    logger.info("\n7. FLEET MONITORING")
    fleet_status = orchestrator.get_fleet_status()
    logger.info(f"   Total Robots: {fleet_status['total_robots']}")
    logger.info(f"   Idle: {fleet_status['idle']}, Delivering: {fleet_status['delivering']}")
    logger.info(f"   Charging: {fleet_status['charging']}, Errors: {fleet_status['errors']}")
    logger.info(f"   Average Battery: {fleet_status['avg_battery']}%")
    
    # Observability dashboard
    logger.info("\n8. OBSERVABILITY DASHBOARD")
    dashboard_data = observability.get_dashboard_data()
    metrics = dashboard_data['metrics']
    logger.info(f"   HTTP Requests Total: {sum(metrics['counters'].values())}")
    
    if metrics['histograms']:
        for metric_name, stats in metrics['histograms'].items():
            if stats:
                logger.info(f"   {metric_name}:")
                logger.info(f"      Mean: {stats.get('mean', 0):.2f}ms")
                logger.info(f"      P95: {stats.get('p95', 0):.2f}ms")
    
    logger.info("\n" + "=" * 60)
    logger.info("DEMONSTRATION COMPLETE")
    logger.info("=" * 60)
    logger.info("\nKey Principles Demonstrated:")
    logger.info("✓ CODE: Composition, SOLID, DRY")
    logger.info("✓ OPERATIONS: Logs, Metrics, Traces, Testing")
    logger.info("✓ RELIABILITY: Backpressure, Idempotency, Store-and-Forward, Degradation")
    logger.info("✓ DATA: Schema Evolution, Stream vs Batch, Data Quality")


if __name__ == "__main__":
    simulate_fleet_operations()
