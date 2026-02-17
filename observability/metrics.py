"""
Observability layer: Logs, Metrics, Traces.
Demonstrates: Comprehensive monitoring for production systems.
"""
from typing import Dict, Optional
from datetime import datetime
from collections import defaultdict
from dataclasses import dataclass, field
import logging
import time

logger = logging.getLogger(__name__)


@dataclass
class Metric:
    """Single metric data point"""
    name: str
    value: float
    timestamp: datetime
    tags: Dict[str, str] = field(default_factory=dict)


class MetricsCollector:
    """
    Metrics collection for observability.
    Demonstrates: Metrics (How is it performing?)
    Single Responsibility: Metrics collection and aggregation.
    """
    def __init__(self):
        self._counters: Dict[str, float] = defaultdict(float)
        self._gauges: Dict[str, float] = {}
        self._histograms: Dict[str, list] = defaultdict(list)
        self._metrics_history: list[Metric] = []
    
    def increment_counter(self, name: str, value: float = 1.0, tags: Optional[Dict] = None) -> None:
        """
        Increment a counter metric.
        Examples: requests_total, errors_total, tasks_completed
        """
        key = self._make_key(name, tags)
        self._counters[key] += value
        self._record_metric(Metric(name, self._counters[key], datetime.now(), tags or {}))
    
    def set_gauge(self, name: str, value: float, tags: Optional[Dict] = None) -> None:
        """
        Set a gauge metric (point-in-time value).
        Examples: active_robots, cpu_percent, memory_usage_mb
        """
        key = self._make_key(name, tags)
        self._gauges[key] = value
        self._record_metric(Metric(name, value, datetime.now(), tags or {}))
    
    def observe_histogram(self, name: str, value: float, tags: Optional[Dict] = None) -> None:
        """
        Record histogram observation (for latency, bandwidth, etc.).
        Examples: request_duration_ms, upload_size_bytes
        """
        key = self._make_key(name, tags)
        self._histograms[key].append(value)
        self._record_metric(Metric(name, value, datetime.now(), tags or {}))
    
    def get_counter(self, name: str, tags: Optional[Dict] = None) -> float:
        """Get current counter value"""
        key = self._make_key(name, tags)
        return self._counters.get(key, 0.0)
    
    def get_gauge(self, name: str, tags: Optional[Dict] = None) -> float:
        """Get current gauge value"""
        key = self._make_key(name, tags)
        return self._gauges.get(key, 0.0)
    
    def get_histogram_stats(self, name: str, tags: Optional[Dict] = None) -> Dict:
        """Get histogram statistics (p50, p95, p99)"""
        key = self._make_key(name, tags)
        values = sorted(self._histograms.get(key, []))
        
        if not values:
            return {}
        
        count = len(values)
        return {
            "count": count,
            "min": values[0],
            "max": values[-1],
            "mean": sum(values) / count,
            "p50": values[int(count * 0.5)],
            "p95": values[int(count * 0.95)] if count > 1 else values[0],
            "p99": values[int(count * 0.99)] if count > 1 else values[0],
        }
    
    def export_metrics(self) -> Dict:
        """
        Export all metrics for monitoring system.
        In production: Prometheus, CloudWatch, Datadog
        """
        return {
            "counters": dict(self._counters),
            "gauges": dict(self._gauges),
            "histograms": {k: self.get_histogram_stats(k) for k in self._histograms.keys()},
        }
    
    def _make_key(self, name: str, tags: Optional[Dict]) -> str:
        """Create metric key with tags"""
        if not tags:
            return name
        tag_str = ",".join(f"{k}={v}" for k, v in sorted(tags.items()))
        return f"{name}{{{tag_str}}}"
    
    def _record_metric(self, metric: Metric) -> None:
        """Record metric to history (for testing/debugging)"""
        self._metrics_history.append(metric)


class Tracer:
    """
    Distributed tracing for request tracking.
    Demonstrates: Traces (Where did it slow down?)
    """
    def __init__(self, metrics_collector: MetricsCollector):
        self._metrics = metrics_collector
        self._active_spans: Dict[str, 'Span'] = {}
    
    def start_span(self, operation_name: str, trace_id: Optional[str] = None) -> 'Span':
        """Start a new trace span"""
        span = Span(operation_name, trace_id, self._metrics)
        self._active_spans[span.span_id] = span
        return span
    
    def end_span(self, span_id: str) -> None:
        """End a trace span"""
        if span_id in self._active_spans:
            del self._active_spans[span_id]


@dataclass
class Span:
    """
    Trace span representing a unit of work.
    Demonstrates: Distributed tracing for performance analysis.
    """
    operation_name: str
    trace_id: Optional[str]
    metrics: MetricsCollector
    start_time: float = field(default_factory=time.time)
    span_id: str = field(default_factory=lambda: f"span-{time.time()}")
    tags: Dict[str, str] = field(default_factory=dict)
    
    def __enter__(self):
        """Context manager entry"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.finish()
        return False
    
    def set_tag(self, key: str, value: str) -> None:
        """Add tag to span"""
        self.tags[key] = value
    
    def finish(self) -> float:
        """
        Finish span and record latency.
        Returns: Duration in milliseconds
        """
        duration_ms = (time.time() - self.start_time) * 1000
        
        # Record latency metric
        self.metrics.observe_histogram(
            f"{self.operation_name}_duration_ms",
            duration_ms,
            self.tags
        )
        
        logger.debug(f"Span {self.operation_name} completed in {duration_ms:.2f}ms")
        return duration_ms


class ObservabilityService:
    """
    Central observability service.
    Demonstrates: Complete observability (Logs + Metrics + Traces)
    """
    def __init__(self):
        self.metrics = MetricsCollector()
        self.tracer = Tracer(self.metrics)
        self._configure_logging()
    
    def _configure_logging(self) -> None:
        """
        Configure structured logging.
        Demonstrates: Logs (What happened?)
        """
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s [%(levelname)s] %(name)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
    
    def record_request(self, endpoint: str, status_code: int, duration_ms: float) -> None:
        """Record HTTP request metrics"""
        self.metrics.increment_counter("http_requests_total", tags={"endpoint": endpoint, "status": str(status_code)})
        self.metrics.observe_histogram("http_request_duration_ms", duration_ms, tags={"endpoint": endpoint})
        
        if status_code >= 400:
            self.metrics.increment_counter("http_errors_total", tags={"endpoint": endpoint, "status": str(status_code)})
    
    def record_backpressure(self, robot_id: str) -> None:
        """Record backpressure event (429 response)"""
        self.metrics.increment_counter("backpressure_events_total", tags={"robot_id": robot_id})
        logger.warning(f"Backpressure event for robot {robot_id}")
    
    def get_dashboard_data(self) -> Dict:
        """
        Get data for monitoring dashboard.
        In production: Grafana, CloudWatch Dashboard
        """
        return {
            "timestamp": datetime.now().isoformat(),
            "metrics": self.metrics.export_metrics(),
        }


# Global observability instance
observability = ObservabilityService()
