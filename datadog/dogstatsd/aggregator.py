import threading
import sys

if sys.version_info[:2] >= (3, 5):
    from typing import Any, Dict, List, Optional  # noqa: F401

from datadog.dogstatsd.metrics import (
    CountMetric,
    GaugeMetric,
    SetMetric,
    MetricAggregator,
)
from datadog.dogstatsd.max_sample_metric import (
    HistogramMetric,
    DistributionMetric,
    TimingMetric,
)
from datadog.dogstatsd.metric_types import MetricType
from datadog.dogstatsd.max_sample_metric_context import MaxSampleMetricContexts
from datadog.util.format import validate_cardinality


class Aggregator(object):
    def __init__(self, max_samples_per_context=0, cardinality=None):
        # type: (int, Optional[str]) -> None
        self.max_samples_per_context = max_samples_per_context
        self.metrics_map = {
            MetricType.COUNT: {},
            MetricType.GAUGE: {},
            MetricType.SET: {},
        }  # type: Dict[str, Dict[Any, MetricAggregator]]
        self.max_sample_metric_map = {
            MetricType.HISTOGRAM: MaxSampleMetricContexts(HistogramMetric),
            MetricType.DISTRIBUTION: MaxSampleMetricContexts(DistributionMetric),
            MetricType.TIMING: MaxSampleMetricContexts(TimingMetric)
        }
        self._locks = {
            MetricType.COUNT: threading.RLock(),
            MetricType.GAUGE: threading.RLock(),
            MetricType.SET: threading.RLock(),
        }
        self.cardinality = cardinality

    def flush_aggregated_metrics(self):
        # type: () -> List[MetricAggregator]
        metrics = []  # type: List[MetricAggregator]
        for metric_type in self.metrics_map.keys():
            with self._locks[metric_type]:
                current_metrics = self.metrics_map[metric_type]
                self.metrics_map[metric_type] = {}
            for metric in current_metrics.values():
                metrics.extend(metric.get_data() if isinstance(metric, SetMetric) else [metric])

        return metrics

    def set_max_samples_per_context(self, max_samples_per_context=0):
        # type: (int) -> None
        self.max_samples_per_context = max_samples_per_context

    def flush_aggregated_sampled_metrics(self):
        # type: () -> List[MetricAggregator]
        metrics = []  # type: List[MetricAggregator]
        for metric_type in self.max_sample_metric_map.keys():
            metric_context = self.max_sample_metric_map[metric_type]
            for metricList in metric_context.flush():
                metrics.extend(metricList)
        return metrics

    def get_context(self, name, tags, cardinality=None):
        # type: (str, Optional[List[str]], Optional[str]) -> Any
        tags_str = u",".join(tags) if tags is not None else ""
        context = u"{}:{}".format(name, tags_str)
        # Metrics submitted with the same name and tags but different
        # cardinalities must not be aggregated together, otherwise they would
        # all be re-emitted with the cardinality of whichever call created the
        # context first. Keep the key unchanged when no cardinality is set so
        # existing (cardinality-less) contexts are preserved.
        if cardinality is None:
            return context
        return context, cardinality

    def count(self, name, value, tags, rate, timestamp=0, cardinality=None):
        # type: (str, Any, Optional[List[str]], Optional[float], int, Optional[str]) -> None
        return self.add_metric(
            MetricType.COUNT, CountMetric, name, value, tags, rate, timestamp, cardinality
        )

    def gauge(self, name, value, tags, rate, timestamp=0, cardinality=None):
        # type: (str, Any, Optional[List[str]], Optional[float], int, Optional[str]) -> None
        return self.add_metric(
            MetricType.GAUGE, GaugeMetric, name, value, tags, rate, timestamp, cardinality
        )

    def set(self, name, value, tags, rate, timestamp=0, cardinality=None):
        # type: (str, Any, Optional[List[str]], Optional[float], int, Optional[str]) -> None
        return self.add_metric(
            MetricType.SET, SetMetric, name, value, tags, rate, timestamp, cardinality
        )

    def add_metric(
        self, metric_type, metric_class, name, value, tags, rate, timestamp=0, cardinality=None
    ):
        # type: (str, Any, str, Any, Optional[List[str]], Optional[float], int, Optional[str]) -> None
        if cardinality is None:
            cardinality = self.cardinality
        validate_cardinality(cardinality)
        context = self.get_context(name, tags, cardinality)
        # Counts and gauges from different seconds must keep their own timestamp.
        if timestamp > 0:
            context = (context, timestamp)
        with self._locks[metric_type]:
            if context in self.metrics_map[metric_type]:
                self.metrics_map[metric_type][context].aggregate(value)
            else:
                self.metrics_map[metric_type][context] = metric_class(
                    name, value, tags, rate, timestamp, cardinality
                )

    def histogram(self, name, value, tags, rate, cardinality=None):
        # type: (str, Any, Optional[List[str]], Optional[float], Optional[str]) -> None
        return self.add_max_sample_metric(
            MetricType.HISTOGRAM, name, value, tags, rate, cardinality
        )

    def distribution(self, name, value, tags, rate, cardinality=None):
        # type: (str, Any, Optional[List[str]], Optional[float], Optional[str]) -> None
        return self.add_max_sample_metric(
            MetricType.DISTRIBUTION, name, value, tags, rate, cardinality
        )

    def timing(self, name, value, tags, rate, cardinality=None):
        # type: (str, Any, Optional[List[str]], Optional[float], Optional[str]) -> None
        return self.add_max_sample_metric(
            MetricType.TIMING, name, value, tags, rate, cardinality
        )

    def add_max_sample_metric(
        self, metric_type, name, value, tags, rate, cardinality=None
    ):
        # type: (str, str, Any, Optional[List[str]], Optional[float], Optional[str]) -> None
        if rate is None:
            rate = 1
        if cardinality is None:
            cardinality = self.cardinality
            validate_cardinality(cardinality)
        context_key = self.get_context(name, tags, cardinality)
        metric_context = self.max_sample_metric_map[metric_type]
        return metric_context.sample(name, value, tags, rate, context_key, self.max_samples_per_context, cardinality)
