import json
import unittest
from unittest.mock import patch

from metrics_correctness import DIRECT_COUNTERS, INTEGRATIONS, direct


class ProcessMetricsTest(unittest.TestCase):
    def snapshot(self, candidate, **values):
        return json.dumps({
            "schema": "statlite-metrics/v1", "status": "UP",
            "integration": INTEGRATIONS[candidate], "started_at": "2026-12-19T00:00:00Z",
            "metrics": dict.fromkeys(DIRECT_COUNTERS, 0) | {"uptime_seconds": 1} | values,
        })

    @patch("sys.platform", "linux")
    def test_linux_process_samples(self):
        for candidate in INTEGRATIONS:
            valid = {"process_cpu_usage": 0, "runtime_heap_used_bytes": 1}
            direct(self.snapshot(candidate, **valid), candidate, after_traffic=True)
            for key in valid:
                for value in (None, -1, False, float("nan"), float("inf")):
                    sample = valid.copy()
                    if value is None:
                        del sample[key]
                    else:
                        sample[key] = value
                    with self.subTest(candidate=candidate, key=key, value=value):
                        with self.assertRaises(AssertionError):
                            direct(self.snapshot(candidate, **sample), candidate, after_traffic=True)
            valid["runtime_heap_used_bytes"] = 0
            with self.assertRaises(AssertionError):
                direct(self.snapshot(candidate, **valid), candidate, after_traffic=True)

    def test_cpu_baseline_and_optional_rust_samples(self):
        direct(self.snapshot("rust-axum"), "rust-axum")
        direct(self.snapshot("jex-coilbase", runtime_heap_used_bytes=1), "jex-coilbase")
        with patch("sys.platform", "darwin"):
            direct(self.snapshot("rust-axum"), "rust-axum", after_traffic=True)
