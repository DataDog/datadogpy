import random
import sys

if sys.version_info[:2] >= (3, 5):
    from typing import List, Optional, cast  # noqa: F401
else:
    from typing import List, Optional  # noqa: F401

    from datadog.util.compat import cast

from datadog.dogstatsd.metric_types import MetricType
from datadog.dogstatsd.metrics import MetricAggregator
from threading import Lock


class MaxSampleMetric(object):
    def __init__(self, name, tags, metric_type, specified_rate=1.0, max_metric_samples=0, cardinality=None):
        # type: (str, Optional[List[str]], str, float, int, Optional[str]) -> None
        self.name = name
        self.tags = tags
        self.lock = Lock()
        self.metric_type = metric_type
        self.max_metric_samples = max_metric_samples
        self.cardinality = cardinality
        self.specified_rate = specified_rate
        self.data = [None] * max_metric_samples if max_metric_samples > 0 else []  # type: List[Optional[float]]
        self.stored_metric_samples = 0
        self.total_metric_samples = 0
        self.skipped_metric_samples = 0

    def sample(self, value):
        # type: (float) -> None
        if self.max_metric_samples == 0:
            self.data.append(value)
        else:
            self.data[self.stored_metric_samples] = value
        self.stored_metric_samples += 1
        self.total_metric_samples += 1

    def maybe_keep_sample_work_unsafe(self, value):
        # type: (float) -> None
        if self.max_metric_samples > 0:
            self.total_metric_samples += 1
            if self.stored_metric_samples < self.max_metric_samples:
                self.data[self.stored_metric_samples] = value
                self.stored_metric_samples += 1
            else:
                # Only points that passed rate sampling compete for a reservoir slot.
                eligible = self.total_metric_samples - self.skipped_metric_samples
                i = random.randint(0, eligible - 1)
                if i < self.max_metric_samples:
                    self.data[i] = value
        else:
            self.sample(value)

    def skip_sample(self):
        # type: () -> None
        self.total_metric_samples += 1
        self.skipped_metric_samples += 1

    def flush(self):
        # type: () -> List[MetricAggregator]
        with self.lock:
            rate = float(self.stored_metric_samples) / self.total_metric_samples
            return [
                # casting self.data[i] to float as it is officially Optional[float]
                # but always float between 0 and self.stored_metric_samples - 1
                MetricAggregator(
                    self.name, self.tags, rate, self.metric_type,
                    cast(float, self.data[i]), cardinality=self.cardinality,
                )
                for i in range(self.stored_metric_samples)
            ]


class HistogramMetric(MaxSampleMetric):
    def __init__(self, name, tags, rate=1.0, max_metric_samples=0, cardinality=None):
        # type: (str, Optional[List[str]], float, int, Optional[str]) -> None
        super(HistogramMetric, self).__init__(name, tags, MetricType.HISTOGRAM, rate, max_metric_samples, cardinality)


class DistributionMetric(MaxSampleMetric):
    def __init__(self, name, tags, rate=1.0, max_metric_samples=0, cardinality=None):
        # type: (str, Optional[List[str]], float, int, Optional[str]) -> None
        super(DistributionMetric, self).__init__(
            name, tags, MetricType.DISTRIBUTION, rate, max_metric_samples, cardinality
        )


class TimingMetric(MaxSampleMetric):
    def __init__(self, name, tags, rate=1.0, max_metric_samples=0, cardinality=None):
        # type: (str, Optional[List[str]], float, int, Optional[str]) -> None
        super(TimingMetric, self).__init__(name, tags, MetricType.TIMING, rate, max_metric_samples, cardinality)
