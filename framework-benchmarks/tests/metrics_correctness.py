"""Exercise the published StatLite contracts using the disposable verifier app."""
from datetime import datetime
import json
import math
import re
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from postgres_correctness import eventually


NATIVE = {
    "spring-jdbc": ("spring", "/actuator/prometheus", "/actuator", "/actuator/health"),
    "quarkus-coilbase": ("quarkus", "/q/metrics", "/q/metrics", "/q/health"),
    "micronaut-data-jdbc": ("micronaut", "/prometheus", "/prometheus", "/health"),
}
HELIDON = ("helidon", "/observe/metrics", None, "/healthz")
INTEGRATIONS = {
    "jex-coilbase": "coilbase",
    "go-net-http": "net-http",
    "rust-axum": "axum",
}
DIRECT_COUNTERS = (
    "requests_total", "responses_404_total", "responses_4xx_total",
    "responses_5xx_total", "request_duration_seconds_total",
)
SAMPLE = re.compile(r'^([A-Za-z_][A-Za-z_0-9]*)(?:\{(.*)\})?\s+(\S+)(?:\s+\d+)?$')
LABEL = re.compile(r'([A-Za-z_][A-Za-z_0-9]*)="((?:[^"\\]|\\.)*)"')


def fetch(base, path, expected=200, accept="application/json"):
    req = Request(base + path, headers={"Accept": accept})
    try:
        response = urlopen(req, timeout=5)
    except HTTPError as error:
        response = error
    with response:
        body = response.read().decode()
        assert response.status == expected, (path, response.status, body[:500])
        return body


def number(value, name, minimum=0):
    assert type(value) in (int, float) and math.isfinite(value) and value >= minimum, (name, value)
    return value


def direct(body, candidate):
    snapshot = json.loads(body)
    assert snapshot["schema"] == "statlite-metrics/v1", snapshot
    assert snapshot["integration"] == INTEGRATIONS[candidate], snapshot
    assert snapshot["status"] == "UP", snapshot
    timestamp = re.fullmatch(
        r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.\d+)?(Z|[+-]\d{2}:\d{2})",
        snapshot["started_at"],
    )
    assert timestamp is not None, snapshot["started_at"]
    # Python 3.10 does not parse arbitrary RFC 3339 fractional precision.
    date, offset = timestamp.groups()
    datetime.fromisoformat(date + offset.replace("Z", "+00:00"))
    metrics = snapshot["metrics"]
    for key in DIRECT_COUNTERS:
        number(metrics[key], key)
    number(metrics["uptime_seconds"], "uptime_seconds", minimum=1e-9)
    if candidate != "rust-axum":
        number(metrics["runtime_heap_used_bytes"], "runtime_heap_used_bytes")
    if candidate == "go-net-http":
        number(metrics["process_cpu_usage"], "process_cpu_usage")
    for key in ("runtime_heap_used_bytes", "process_cpu_usage"):
        if key in metrics:
            number(metrics[key], key)
    return metrics


def prometheus(body, target_type):
    if target_type == "helidon":
        prefix = "http_server_request_duration_seconds"
        method_tag, status_tag, route_tag = "http_request_method", "http_response_status_code", "http_route"
        runtime_names = ("memory_usedHeap_bytes", "jvm_uptime_seconds")
    else:
        prefix = "http_server_requests_seconds"
        method_tag, status_tag, route_tag = "method", "status", "uri"
        runtime_names = ("jvm_memory_used_bytes", "process_uptime_seconds",
                         "process_cpu_usage", "process_start_time_seconds")
    dimensions = {
        "helidon": {method_tag, status_tag},
        "spring": {"method", "status", "uri"},
        "quarkus": {"method", "status", "outcome"},
        "micronaut": {"method", "status", "uri", "exception"},
    }[target_type]
    http = {}
    runtime = {}
    for line in body.splitlines():
        match = SAMPLE.fullmatch(line)
        if match is None:
            continue
        name, raw_labels, raw_value = match.groups()
        labels = dict(LABEL.findall(raw_labels or ""))
        if name in (prefix + "_count", prefix + "_sum"):
            if not dimensions.issubset(key for key, value in labels.items() if value):
                continue
            status = labels[status_tag]
            if labels[method_tag] != "GET":
                continue
            if status == "200" and labels.get(route_tag) != "/api/quotes/latest":
                continue
            key = ("count" if name.endswith("_count") else "duration", status)
            http[key] = http.get(key, 0) + number(float(raw_value), name)
        elif name in runtime_names and name != "jvm_memory_used_bytes":
            runtime[name] = number(float(raw_value), name)
        elif name == "jvm_memory_used_bytes" and labels.get("area") == "heap":
            runtime[name] = runtime.get(name, 0) + number(float(raw_value), name)
    for name in runtime_names:
        assert name in runtime, (target_type, name)
    heap, uptime = runtime_names[:2]
    assert runtime[heap] > 0 and runtime[uptime] > 0, runtime
    return http


def check(base, candidate, output):
    contract, path, target_path, health = (
        HELIDON if candidate == "helidon-data-jdbc" else NATIVE.get(candidate, (
            "statlite-metrics", "/statlite/metrics", "/statlite/metrics", None,
        ))
    )
    accept = "text/plain" if health else "application/json"

    def parse(body):
        return prometheus(body, contract) if health else direct(body, candidate)

    baseline = fetch(base, path, accept=accept)
    (output / "metrics-before-traffic.txt").write_text(baseline)
    before = parse(baseline)
    if health:
        health_body = fetch(base, health)
        (output / "metrics-health.json").write_text(health_body)
        assert json.loads(health_body)["status"] == "UP", health_body

    fetch(base, "/api/quotes/latest")
    fetch(base, "/missing-observability-check", 404)
    fetch(base, "/users/1/portfolio", 503)

    def observed():
        body = fetch(base, path, accept=accept)
        (output / "metrics-after-traffic.txt").write_text(body)
        after = parse(body)
        if health:
            for status in ("200", "404", "503"):
                count = ("count", status)
                duration = ("duration", status)
                if after.get(count, 0) <= before.get(count, 0):
                    return False
                if after.get(duration, 0) <= before.get(duration, 0):
                    return False
        else:
            if candidate == "rust-axum" and sys.platform == "linux":
                # The baseline scrape initializes the Linux CPU sampler.
                number(after.get("process_cpu_usage"), "process_cpu_usage")
                number(after.get("runtime_heap_used_bytes"), "runtime_heap_used_bytes", minimum=1)
            for key, delta in zip(DIRECT_COUNTERS[:4], (3, 1, 1, 1)):
                if after[key] - before[key] != delta:
                    return False
            if after[DIRECT_COUNTERS[-1]] <= before[DIRECT_COUNTERS[-1]]:
                return False
        return True

    try:
        eventually(observed, 3)
    except AssertionError as failure:
        raise AssertionError(f"{candidate}: metrics acceptance failed at {path}: {failure}") from failure
    return {
        "target_type": contract if target_path else None,
        "target_path": target_path,
        "metrics_path": path,
        "health_path": health,
    }
