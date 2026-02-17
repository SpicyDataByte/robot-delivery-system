# Fleet Delivery System 🤖

A comprehensive demonstration of engineering best practices for a robotics company managing a fleet of robots. This project showcases production-ready patterns across **Code Quality, Operations, Reliability, and Data Engineering** in under 1000 lines of Python.

## 🎯 Use Case

Robotics delivery company with:
- **2000 robots** making deliveries 24/7
- Real-time telemetry streaming (location, battery, status)
- Task assignment and coordination
- Real-time alerts for critical conditions
- Batch analytics for optimization

## 🏗️ Architecture Overview

```
┌─────────────┐
│   Robots    │ (Fleet of 2000)
│  (Edge)     │
└──────┬──────┘
       │ Telemetry + Store-and-Forward
       ▼
┌─────────────────┐
│  Orchestrator   │ Rate Limiting + Backpressure + Idempotency
└────────┬────────┘
         │
    ┌────┴─────┐
    ▼          ▼
┌────────┐  ┌────────┐
│ Stream │  │ Batch  │
│Process │  │Process │
└────────┘  └────────┘
  Real-time   Analytics
  Alerts      Reports
```

## 📚 Engineering Principles Demonstrated

### 1️⃣ CODE (OOP & Maintainability)

#### **Composition over Inheritance** ✅
```python
# Robot HAS components, doesn't inherit from them
robot = Robot(
    battery=Battery(),      # Injected dependency
    gps=GPSModule(),       # Injected dependency
    storage=LocalStorage(), # Injected dependency
    network=NetworkClient() # Injected dependency
)
```
**Where:** [robot/robot.py](robot/robot.py), [robot/components.py](robot/components.py)

#### **SOLID Principles** ✅
- **Single Responsibility**: Each class has one job
  - `Battery` → Power management only
  - `GPSModule` → Location tracking only
  - `TaskRegistry` → Idempotency tracking only
- **Open/Closed**: Add new sensors/rules without modifying existing code
- **Liskov Substitution**: `PowerSource` interface can be swapped
- **Interface Segregation**: Small interfaces (`PowerSource`, `LocationProvider`, `DataStore`)
- **Dependency Inversion**: Depend on abstractions, not concrete classes

**Where:** [robot/components.py](robot/components.py)

#### **DRY (Don't Repeat Yourself)** ✅
- Shared Pydantic schemas in `shared/schemas.py`
- Reusable components across all robots
- Shared observability infrastructure

**Where:** [shared/schemas.py](shared/schemas.py)

---

### 2️⃣ OPERATIONS (Safety Net)

#### **Observability: Logs + Metrics + Traces** ✅

**Logs** (What happened?)
```python
logger.error("Battery critical during task - aborting")
```

**Metrics** (How is it performing?)
```python
metrics.increment_counter("http_requests_total", tags={"status": "200"})
metrics.observe_histogram("request_duration_ms", 45.2)
```

**Traces** (Where did it slow down?)
```python
with tracer.start_span("collect_telemetry") as span:
    # ... work ...
    duration = span.finish()  # Records latency
```

**Where:** [observability/metrics.py](observability/metrics.py)

#### **Testing: Unit + Integration + Contract** ✅

**Unit Tests**: Does this function work?
```bash
pytest tests/test_robot.py::TestBattery::test_critical_threshold
```

**Integration Tests**: Do services communicate?
```bash
pytest tests/test_integration.py::TestRobotToOrchestratorIntegration
```

**Contract Tests**: Did the schema change break compatibility?
```bash
pytest tests/test_integration.py::TestContractTesting
```

**Where:** [tests/](tests/)

---

### 3️⃣ RELIABILITY (Distributed Systems)

#### **Backpressure** ✅
The system says "I'm full, stop sending."
```python
# Orchestrator returns 429 when overloaded
status_code, message = orchestrator.receive_telemetry(telemetry)
if status_code == 429:
    # Robot stores locally and retries later
    storage.store(key, data)
```
**Where:** [orchestrator/service.py](orchestrator/service.py), [orchestrator/rate_limiter.py](orchestrator/rate_limiter.py)

#### **Idempotency** ✅
Doing the same thing twice doesn't double the effect.
```python
# Task assignment with idempotency key
task = DeliveryTask(
    task_id="TASK-ABC123XY",
    idempotency_key="unique-key-123"  # Critical!
)
# Second call with same key returns cached result
```
**Where:** [orchestrator/service.py](orchestrator/service.py), [robot/robot.py](robot/robot.py)

#### **Store-and-Forward** ✅
Don't crash if network is down. Save locally, retry later.
```python
success, error = network.send_telemetry(data)
if not success:
    storage.store(key, data)  # Save for retry
```
**Where:** [robot/components.py](robot/components.py)

#### **Degradation Strategy** ✅
If "Fancy AI" fails, fall back to "Dumb Rules."
```python
if battery.is_critical():
    # Refuse new tasks - safe degradation
    logger.warning("Cannot accept task - battery critical")
    return False
```
**Where:** [robot/robot.py](robot/robot.py)

---

### 4️⃣ ENGINEERING DATA (The Flow)

#### **Schema Evolution** ✅
```python
class TelemetryV1(BaseModel):
    version: Literal["1.0"] = "1.0"
    battery_level: float
    # ...

class TelemetryV2(TelemetryV1):  # Extends V1
    version: Literal["2.0"] = "2.0"
    load_weight_kg: Optional[float] = None  # New field
    speed_kmh: Optional[float] = None       # New field
```
**Where:** [shared/schemas.py](shared/schemas.py)

#### **Stream vs. Batch Processing** ✅

**Stream Processing**: Real-time, low latency
- **Use Case**: Collision alerts, low battery warnings
- **Strategy**: Process each event immediately
- **Where:** [pipeline/stream_processor.py](pipeline/stream_processor.py)

**Batch Processing**: Periodic, high throughput
- **Use Case**: Daily battery analysis, route optimization
- **Strategy**: Aggregate data, load to BigQuery
- **Where:** [pipeline/batch_processor.py](pipeline/batch_processor.py)

#### **Data Quality** ✅
"Garbage In, Garbage Out" - Validate at the edge.
```python
# Pydantic validates data before sending
telemetry = TelemetryV2(
    robot_id="ROBOT-0001",  # Validated: must match ROBOT-\d{4}
    battery_level=85.0,     # Validated: 0-100 only
    # ... automatic validation
)
```
**Where:** [shared/schemas.py](shared/schemas.py), [pipeline/batch_processor.py](pipeline/batch_processor.py)

---

## 🚀 Quick Start

### Installation
```bash
cd fleet-delivery-system
pip install -r requirements.txt
```

### Run Demo
```bash
python demo.py
```

### Run Tests
```bash
# All tests
pytest

# Specific test categories
pytest tests/test_robot.py           # Unit tests
pytest tests/test_orchestrator.py    # Unit tests
pytest tests/test_integration.py     # Integration & Contract tests

# With coverage
pytest --cov=. --cov-report=term-missing
```

---

## 📁 Project Structure

```
fleet-delivery-system/
├── shared/
│   └── schemas.py              # Pydantic schemas (versioned)
├── robot/
│   ├── components.py           # Battery, GPS, Storage (Composition)
│   ├── robot.py               # Robot class (uses composition)
│   └── __init__.py
├── orchestrator/
│   ├── service.py             # Fleet orchestrator (backpressure)
│   ├── rate_limiter.py        # Rate limiting logic
│   └── __init__.py
├── pipeline/
│   ├── stream_processor.py    # Real-time alerts
│   ├── batch_processor.py     # Analytics
│   └── __init__.py
├── observability/
│   ├── metrics.py             # Logs, Metrics, Traces
│   └── __init__.py
├── tests/
│   ├── test_robot.py          # Unit tests
│   ├── test_orchestrator.py  # Unit tests
│   └── test_integration.py    # Integration & Contract tests
├── demo.py                     # Full demonstration
├── requirements.txt
└── README.md
```


---

## 📊 Code Metrics

- **Total Lines**: ~950 (under 1000 target ✅)
- **Test Coverage**: Comprehensive unit, integration, contract tests
- **Components**: 8 main modules
- **Principles**: 15+ engineering patterns demonstrated

---

## 🔑 Key Takeaways

1. **Composition > Inheritance**: Flexible, maintainable, testable
2. **SOLID Principles**: Single responsibility, dependency inversion
3. **Observability**: Logs + Metrics + Traces for production confidence
4. **Reliability Patterns**: Backpressure, idempotency, store-and-forward, degradation
5. **Data Quality**: Validate at edge, version schemas, separate stream/batch
6. **Testing**: Unit (components), Integration (services), Contract (schemas)

---

## 📖 Further Reading

- **Composition over Inheritance**: [Effective Python](https://effectivepython.com/)
- **SOLID Principles**: [Clean Architecture by Robert Martin](https://www.oreilly.com/library/view/clean-architecture-a/9780134494166/)
- **Distributed Systems**: [Designing Data-Intensive Applications by Martin Kleppmann](https://dataintensive.net/)
- **Observability**: [Observability Engineering by Charity Majors](https://www.oreilly.com/library/view/observability-engineering/9781492076438/)

