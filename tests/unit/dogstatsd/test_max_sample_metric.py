import unittest

from mock import patch

from datadog.dogstatsd.max_sample_metric import DistributionMetric, HistogramMetric, TimingMetric


class TestMaxSampleMetric(unittest.TestCase):
    def test_reservoir_draw_counts_only_eligible_samples(self):
        for metric_type in (HistogramMetric, DistributionMetric, TimingMetric):
            metric = metric_type("latency", None, rate=0.5, max_metric_samples=1)
            metric.skip_sample()
            metric.maybe_keep_sample_work_unsafe(10)
            metric.skip_sample()
            with patch("datadog.dogstatsd.max_sample_metric.random.randint", return_value=0) as draw:
                metric.maybe_keep_sample_work_unsafe(20)
                draw.assert_called_once_with(0, 1)

            # The replacement probability is 1/2, but the wire rate is 1/4.
            point, = metric.flush()
            self.assertEqual(point.value, 20)
            self.assertEqual(point.rate, 0.25)

    def test_reservoir_draw_without_rate_sampling(self):
        metric = HistogramMetric("latency", None, max_metric_samples=2)
        metric.maybe_keep_sample_work_unsafe(10)
        metric.maybe_keep_sample_work_unsafe(20)
        with patch("datadog.dogstatsd.max_sample_metric.random.randint", return_value=2) as draw:
            metric.maybe_keep_sample_work_unsafe(30)
            draw.assert_called_once_with(0, 2)
        self.assertEqual([point.value for point in metric.flush()], [10, 20])
