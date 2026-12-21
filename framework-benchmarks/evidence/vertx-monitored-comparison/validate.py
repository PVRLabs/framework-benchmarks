#!/usr/bin/env python3
"""Validate published phase summaries, request counts and sampled app CPU."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
with (ROOT / 'measurements.csv').open(newline='') as stream:
    rows = list(csv.DictReader(stream))
with (ROOT / 'app-cpu-samples.csv').open(newline='') as stream:
    samples = list(csv.DictReader(stream))
data = json.loads((ROOT / 'phase-results.json').read_text())
assert data['source_revision'] == 'fa9c3e646eb0529b124132080cbb4a67146ebada'
expected = {(name, str(round_no)) for name in ('jex-coilbase', 'spring-boot', 'helidon-data-jdbc', 'vertx') for round_no in (1, 2)}
assert {(r['candidate'], r['round']) for r in rows} == expected and len(rows) == 8
runs = {(r['candidate'], str(r['round'])): r for r in data['runs']}
assert set(runs) == expected and len(data['runs']) == 8
assert {(s['candidate'], s['round']) for s in samples} == expected
for row in rows:
    key = row['candidate'], row['round']
    run = runs[key]
    assert run['status'] == 'completed' and run['compatible']
    cleanup = run['guest_cleanup']
    assert cleanup['status'] == 'completed' and cleanup['postgres_stopped'] and not cleanup['forced_shutdown'] and cleanup['oom_kill_delta'] == 0
    for name, offered in (('light', 150), ('warmup', 12500), ('sustained', 18500)):
        phase = run['phases'][name]
        assert phase['offered'] == phase['successful'] == offered
        assert not any(phase[k] for k in ('errors', 'timeouts', 'unsent'))
    phase = run['phases']['sustained']
    pairs = {'ready_seconds': run['phases']['startup']['ready_seconds'], 'idle_peak_rss_mib': run['phases']['idle']['app_rss_mib'], 'sustained_peak_rss_mib': phase['app_rss_mib'], 'guest_busy_cpu_percent': 100 - phase['guest_cpu_idle_pct'] - phase['guest_cpu_iowait_pct'], 'postgres_peak_pss_mib': phase['postgres_pss_mib'], 'min_available_mib': phase['available_mib'], 'p95_ms': phase['p95_ms'], 'p99_ms': phase['p99_ms'], 'dispatch_p99_ms': phase['dispatch_p99_ms']}
    for col, value in pairs.items():
        assert abs(float(row[col]) - value) < 1e-9, (key, col)
    for col in ('offered', 'successful', 'errors', 'timeouts', 'unsent'):
        assert int(row[col]) == phase[col]
    ss = [s for s in samples if (s['candidate'], s['round']) == key]
    assert len(ss) == int(row['samples']) >= 2
    elapsed = float(ss[-1]['seconds_since_first_sample']) - float(ss[0]['seconds_since_first_sample'])
    assert elapsed > 0
    cpu = (int(ss[-1]['cpu_ticks']) - int(ss[0]['cpu_ticks'])) / elapsed
    assert abs(float(row['app_cpu_percent']) - cpu) < 1e-9
assert sum(int(row['successful']) for row in rows) == 148000
print('PASS: eight runs, 148,000 sustained successes, phase metrics, cleanup and sampled application CPU')
