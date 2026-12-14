#!/usr/bin/env python3
"""Run a benchmark suite or regenerate its offline evidence report."""
import argparse
from datetime import datetime, timezone
from html import escape
import hashlib
import importlib
import json
import math
from pathlib import Path
import platform
import re
import signal
import subprocess
from urllib.parse import quote

import benchmark_config

runner = importlib.import_module('colocated-run')
memory = importlib.import_module('colocated-summary')

STACKS = {
    'jex-coilbase': 'Avaje Jex + CoilBase + HikariCP',
    'quarkus-coilbase': 'Quarkus REST + CoilBase + Agroal',
    'spring-boot': 'Spring Boot (Tomcat) + Spring JDBC + HikariCP',
}
FOUR_CANDIDATE_STACKS = {**STACKS, 'micronaut-data-jdbc': 'Micronaut HTTP + Data JDBC + HikariCP'}
GO_COMPARISON_STACKS = {**STACKS, 'go-net-http': 'Go net/http + pgxpool'}
RUST_COMPARISON_STACKS = {
    'jex-coilbase': STACKS['jex-coilbase'],
    'spring-boot': STACKS['spring-boot'],
    'go-net-http': GO_COMPARISON_STACKS['go-net-http'],
    'rust-axum': 'Rust Axum + SQLx',
}
REFERENCE_STACKS = {
    'jex-coilbase': STACKS['jex-coilbase'],
    'spring-boot': STACKS['spring-boot'],
    'quarkus-coilbase': STACKS['quarkus-coilbase'],
    'micronaut-data-jdbc': FOUR_CANDIDATE_STACKS['micronaut-data-jdbc'],
    'helidon-data-jdbc': 'Helidon WebServer + Data JDBC',
    'go-net-http': GO_COMPARISON_STACKS['go-net-http'],
    'rust-axum': RUST_COMPARISON_STACKS['rust-axum'],
}
NATIVE = {
    'go-net-http': ('Go', 'fb-go-http'),
    'rust-axum': ('Rust', 'fb-rust-axum'),
}


def suite_stacks(go_comparison=False, rust_comparison=False, selection=None):
    if selection is not None:
        check(bool(selection) and len(selection) == len(set(selection)) and
              all(key in REFERENCE_STACKS for key in selection), 'Invalid candidate selection')
        return {key: REFERENCE_STACKS[key] for key in REFERENCE_STACKS if key in selection}
    if rust_comparison:
        return RUST_COMPARISON_STACKS
    return GO_COMPARISON_STACKS if go_comparison else FOUR_CANDIDATE_STACKS


PUBLIC_FIXTURE_SHA256 = 'c0aa93e19e0dead195427852c7743a5b31949e2bacc0ea1da41f9298fb94aae1'
STACK_JARS = re.compile(r'^(?:.*\.)?(?:avaje-jex|avaje-http-api|coilbase-core|coilbase-jex|'
                        r'HikariCP|postgresql|quarkus-rest|agroal-pool|spring-boot|'
                        r'spring-jdbc|tomcat-embed-core|micronaut-http-server-netty|micronaut-data-jdbc|micronaut-jdbc-hikari|'
                        r'helidon-webserver|helidon-data-jdbc|jdbi3-core)-[0-9].*\.jar$')
POSTGRES = dict(max_connections='10', superuser_reserved_connections='1', jit='off',
                max_parallel_workers_per_gather='0', max_parallel_workers='0',
                shared_buffers='2048 8kB', work_mem='1024 kB',
                maintenance_work_mem='16384 kB', io_method='worker', fsync='on',
                autovacuum='on', wal_level='replica')
PHASES = ('startup', 'idle', 'light', 'warmup', 'sustained')
ROSTER_ERROR = 'Expected exactly one bundle or manifest entry for each of: ' + ', '.join(STACKS)
MAX_SAMPLE_GAP_SECONDS = 3


def protocol(preparation=False, *, config=None, version='v2'):
    values = benchmark_config.STANDARD if config is None else config
    protocol_id = version if values == benchmark_config.STANDARD else f'{version}-custom'
    postgres = {**POSTGRES, 'ssl': 'off'} if version == 'v3' else POSTGRES
    return dict(id=protocol_id + ('-preparation' if preparation else ''),
                jvm=list(values['jvm']), java_executable=values['java_executable'],
                guest='QEMU/KVM, 1 vCPU, 512 MiB allocated, zero swap',
                postgres=postgres, pool_max=4, quote_poll_seconds=60,
                replay_step_seconds=3600, stabilize_seconds=1 if preparation else 10,
                idle_seconds=runner.PREPARATION_IDLE_SECONDS if preparation else 30,
                light_seconds=3 if preparation else 30,
                warmup_seconds=3 if preparation else 125,
                sustained_seconds=3 if preparation else 185,
                light_rate=5, sustained_rate=100, workers=8, pending_capacity=32,
                guest_cpu_counters=True, users=1000, seed=42, sample_window_markers=True,
                operations=dict(portfolio=40, edit=25, valuation=25, latest=8, history=2),
                rounds=2, jdk_build=values['jdk_build'], timeout_seconds=5,
                fixture_sha256=PUBLIC_FIXTURE_SHA256, postgres_version='18.7')


LABELS = {
    'jex-coilbase': 'Jex + Jdbi',
    'quarkus-coilbase': 'Quarkus + Jdbi',
    'spring-boot': 'Spring Boot + JDBC',
    'micronaut-data-jdbc': 'Micronaut Data JDBC',
    'helidon-data-jdbc': 'Helidon Data JDBC',
    'go-net-http': 'Go net/http',
    'rust-axum': 'Rust Axum + SQLx',
}
IMPLEMENTATIONS = {
    **REFERENCE_STACKS,
    'go-net-http': GO_COMPARISON_STACKS['go-net-http'],
    'rust-axum': 'Rust + Axum + Tokio + SQLx',
    'jex-coilbase': 'Jex + CoilBase + Jdbi + HikariCP',
    'quarkus-coilbase': 'Quarkus REST + CoilBase + Jdbi + Agroal',
    'spring-boot': 'Spring Boot + Spring JDBC + HikariCP',
    'micronaut-data-jdbc': 'Micronaut HTTP + Micronaut Data JDBC + HikariCP',
}


def candidate_label(candidate):
    label = LABELS[candidate["id"]]
    if "round" in candidate:
        return f"{label} · Round {candidate['round']}"
    return label


def round_path(number):
    return f'round-{number:02d}'


def read_json(path):
    return json.loads(path.read_text())


def persist(path, data):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, indent=2)+'\n')
    temp.replace(path)


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def positive(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def validate_sample_coverage(timestamps, duration, bounds=None):
    check(len(timestamps) >= max(2, math.ceil(duration/2)) and all(map(positive, timestamps)),
          'Insufficient memory sample coverage')
    check(all(0 < end-start <= MAX_SAMPLE_GAP_SECONDS
              for start, end in zip(timestamps, timestamps[1:])),
          'Memory sample timestamps are out of order or more than 3 seconds apart')
    if bounds is None:
        # Earlier MVP evidence did not record both idle and warm-up edges.
        check(timestamps[-1]-timestamps[0] >= duration-MAX_SAMPLE_GAP_SECONDS,
              'Memory samples do not span the phase')
    else:
        start, end = bounds
        check(0 <= timestamps[0]-start <= MAX_SAMPLE_GAP_SECONDS
              and 0 <= end-timestamps[-1] <= MAX_SAMPLE_GAP_SECONDS,
              'Memory samples do not cover the phase boundaries')


def cpu_metrics(start, end):
    def parse(value):
        fields = value.split()
        check(fields[0] == 'cpu' and len(fields) >= 9, 'Invalid guest CPU counters')
        return [int(v) for v in fields[1:9]]
    before, after = parse(start), parse(end)
    delta = [y-x for x, y in zip(before, after)]
    check(all(v >= 0 for v in delta) and sum(delta) > 0, 'Invalid guest CPU counter delta')
    return dict(guest_cpu_idle_pct=100 * delta[3] / sum(delta),
                guest_cpu_iowait_pct=100 * delta[4] / sum(delta))


def inspect_candidate(root, candidate, settings):
    run = root/candidate['evidence']
    guest = run/'guest'
    errors = list(candidate.get('execution_errors', []))
    issues = (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError)

    def read_phase(operation):
        try:
            return operation()
        except FileNotFoundError as exc:
            return dict(status='missing' if candidate['execution'] != 'pending' else 'incomplete',
                        reason=str(Path(exc.filename).relative_to(run))+' unavailable')
        except issues as exc:
            return dict(status='incomplete', reason=str(exc))

    def summary():
        result = read_json(guest/'summary.json')
        check(result['candidate'] == candidate['id'], 'Guest candidate identity mismatch')
        return result

    def sample_metrics(phase, prefix, duration):
        rows = samples[phase]
        check(summary()['sample_counts'][phase] == len(rows), 'Sample count mismatch')
        start_path = guest/f'{prefix}-start.json'
        end_path = guest/f'{prefix}-end.json'
        bounds = None
        check(start_path.is_file() and end_path.is_file(), 'Guest phase window markers are missing')
        start = read_json(start_path)['monotonic']
        end = read_json(end_path)['monotonic']
        check(positive(start) and positive(end) and end-start >= duration, 'Guest phase window is incomplete')
        bounds = (start, end)
        rows = memory.samples_within(rows, start, end)
        validate_sample_coverage([row['monotonic'] for row in rows], duration, bounds)
        item = memory.summarize_phase(rows)
        cpu = {}
        if settings['guest_cpu_counters']:
            cpu = cpu_metrics(read_json(start_path)['cpu_stat'], read_json(end_path)['cpu_stat'])
        return dict(**cpu, app_rss_mib=item['app']['process_rss_max_kib']/1024,
                    app_pss_mib=item['app']['process_pss_max_kib']/1024,
                    postgres_pss_mib=item['postgres']['sampled_pss_sum_max_kib']/1024,
                    available_mib=item['mem_available_min_kib']/1024,
                    samples=item['samples'])

    def startup():
        info = summary()
        if not positive(info.get('ready_seconds')):
            return dict(status='failed' if info['status'] == 'failed' else 'incomplete',
                        reason='Application readiness was not recorded')
        check(read_json(guest/'ready.json')['status'] == 'UP', 'Readiness did not return UP')
        check(positive(info['postgres_start_seconds']), 'Invalid PostgreSQL startup time')
        return dict(status='completed', ready_seconds=info['ready_seconds'],
                    postgres_seconds=info['postgres_start_seconds'])

    def idle():
        check((guest/'connections-after-idle.txt').stat().st_size > 0, 'Idle check is empty')
        check(summary()['idle_seconds'] == settings['idle_seconds'], 'Idle duration mismatch')
        return dict(status='completed', **sample_metrics('idle', 'idle', settings['idle_seconds']))

    def load(name, phase, rate, window):
        status = read_json(run/f'{name}-status.json')
        if status['status'] not in ('completed', 'workload-failed'):
            return dict(status='incomplete', reason=status.get('reason', 'Driver did not finish'))
        config = read_json(run/f'{name}-config.json')
        expected = dict(rate=rate, duration_seconds=settings[window], seed=settings['seed'],
                        users=settings['users'], operations=settings['operations'],
                        concurrency=settings['workers'], pending_capacity=settings['pending_capacity'])
        if 'timeout_seconds' in settings:
            expected['timeout_seconds'] = settings['timeout_seconds']
        check(all(config[key] == value for key, value in expected.items()), 'Suite workload mismatch')
        data = read_json(run/f'{name}.json')
        runner.validate_load(data, config, status['wall_seconds'])
        result = dict(offered=data['offered'], completed=data['completed'], successful=data['successful'],
                      errors=data['errors'], timeouts=data['timed_out'], unsent=data['unsent'],
                      achieved_rps=data['achieved_requests_per_second_including_drain'])
        if data['latency_ms']:
            result.update(p95_ms=data['latency_ms']['p95'], p99_ms=data['latency_ms']['p99'])
        for source, metric in [('dispatch_lag_ms', 'dispatch_p99_ms'),
                               ('queue_wait_ms', 'queue_p99_ms'), ('http_ms', 'http_p99_ms')]:
            if data[source]:
                result[metric] = data[source]['p99']
        if status['status'] == 'workload-failed' or data['errors'] or data['unsent'] or status['exit_code']:
            return dict(result, status='failed', reason=status.get('reason', 'Workload failed'))
        try:
            if phase == 'warmup':
                (guest/'measurement-start.json').stat()
            prefix = memory.PHASE_MARKERS[phase]
            result.update(sample_metrics(phase, prefix, settings[window]))
        except issues as exc:
            return dict(result, status='incomplete', reason=f'Guest phase evidence: {exc}')
        return dict(result, status='completed')

    try:
        samples = memory.read_samples(guest)
    except issues as exc:
        samples = {}
        if not isinstance(exc, FileNotFoundError):
            errors.append(f'Invalid guest samples: {exc}')
    phases = {
        'startup': read_phase(startup),
        'idle': read_phase(idle),
        'light': read_phase(lambda: load('light', 'light-load', settings['light_rate'], 'light_seconds')),
        'warmup': read_phase(lambda: load('warmup', 'warmup', settings['sustained_rate'], 'warmup_seconds')),
        'sustained': read_phase(lambda: load('load', 'measurement', settings['sustained_rate'], 'sustained_seconds')),
    }

    runtime = {}
    compatible = False
    try:
        if settings['id'].split('-')[0] == 'v3':
            transport = read_json(guest/'postgres-v3.json')
            check(isinstance(transport, dict) and
                  transport.get('package') == '18.7-1.pgdg13+5' and
                  transport.get('ssl') == 'off' and transport.get('address') == '127.0.0.1' and
                  transport.get('password_required') is True and
                  type(transport.get('application_sessions')) is int and
                  1 <= transport['application_sessions'] <= settings['pool_max'],
                  'Invalid PostgreSQL v3 transport evidence')
        host_file = run/'environment/host.txt'
        host = host_file.read_text().splitlines()
        runtime['Host'] = host[1] + ' / ' + next(line.split(':', 1)[1].strip() for line in host
                                                 if line.startswith('Model name:'))
        guest_env = (guest/'environment.txt').read_text().splitlines()
        runtime['Guest'] = guest_env[0] + ' / ' + next(line for line in guest_env
                                                      if line.startswith('PRETTY_NAME='))
        vm = read_json(run/'environment/vm.json')
        runtime['VM'] = f"{vm['vmType']}, {vm['cpus']} vCPU, {vm['memory']/1024**2:g} MiB allocated"
        runtime['Guest memory'] = next(line.strip() for line in guest_env if line.startswith('Mem:'))
        runtime['Guest swap'] = next(line.strip() for line in guest_env if line.startswith('Swap:'))
        settings_rows = (line.split('|') for line in (guest/'postgres-settings.txt').read_text().splitlines())
        pg = {row[0].strip(): ' '.join(part.strip() for part in row[1:3] if part.strip())
              for row in settings_rows if len(row) == 4}
        runtime['PostgreSQL'] = pg['server_version']
        info = summary()
        native = NATIVE.get(candidate['id'])
        launch = read_json(guest/'launch.json')
        if native:
            language, binary = native
            build = (guest/f'{language.lower()}-build.txt').read_text().strip()
            runtime[f'{language} build'] = build
            runtime[f'{language} launch'] = ' '.join(launch['command'])
            if language == 'Go':
                check(build.startswith('go\tgo') and 'github.com/jackc/pgx/v5' in build,
                      'Go build metadata is missing')
            else:
                check(build.startswith('rustc ') and 'profile: release' in build.splitlines()
                      and 'target: x86_64-unknown-linux-gnu' in build.splitlines()
                      and all(re.search(rf'^{crate} [0-9]', build, re.M)
                              for crate in ('axum', 'sqlx', 'tokio', 'serde')),
                      'Rust release build metadata is missing')
            check(launch['command'] == [str(Path(candidate['bundle'])/binary)],
                  f'Unexpected {language} launch')
            check(any(Path(name) == Path(binary)
                      for name in artifact_hashes(run/'environment/artifacts.txt')),
                  f'{language} binary hash is missing')
        else:
            runtime['JDK'] = (guest/'java.txt').read_text().strip()
            runtime['JVM flags'] = ' '.join(info['flags'])
            runtime['Java launch'] = ' '.join(launch['command'])
            artifacts = (run/'environment/artifacts.txt').read_text().splitlines()
            runtime['Stack JARs'] = ', '.join(sorted(jar for line in artifacts if '  ./' in line
                                                   for jar in [Path(line.split('  ', 1)[1]).name]
                                                   if STACK_JARS.fullmatch(jar)))
        check(vm['vmType'] == 'qemu' and vm['cpus'] == 1 and vm['memory'] == 512*1024**2
              and any('KVM' in line for line in guest_env if line.startswith('Hypervisor vendor:'))
              and runtime['Guest swap'].split()[1:] == ['0', '0', '0'], 'Unexpected guest configuration')
        if not native:
            custom = '-custom' in settings['id']
            if not custom:
                check(runtime['JDK'].startswith('openjdk version "27"'), 'Unexpected JDK')
            if 'jdk_build' in settings:
                build = settings['jdk_build']
                matches = (re.search(r'\bbuild ' + re.escape(build) + r'(?=[,)])', runtime['JDK'])
                           if custom else f'build {build})' in runtime['JDK'])
                check(matches, 'Unexpected JDK build')
            if 'java_executable' in settings:
                check(launch['command'][:1+len(settings['jvm'])] ==
                      [settings['java_executable'], *settings['jvm']], 'Java launch differs from the suite configuration')
        check(pg['server_version'].startswith('18.'), 'Unexpected PostgreSQL major version')
        if 'fixture_sha256' in settings:
            check(pg['server_version'].split()[0] == settings['postgres_version'], 'Unexpected PostgreSQL version')
            inputs = read_json(run/'inputs.json')
            check(inputs['quotes-2026-09-30.csv'] == settings['fixture_sha256'], 'Unexpected replay fixture')
            check(set(inputs) == {'server.py', 'quotes-2026-09-30.csv', 'run.py'}
                  and all(re.fullmatch(r'[0-9a-f]{64}', digest) for digest in inputs.values()),
                  'Invalid fixture or workload hash inventory')
        check(all(pg[key] == value for key, value in settings['postgres'].items()),
              'PostgreSQL settings differ from the suite protocol')
        check(info['flags'] == ([] if native else settings['jvm']), 'JVM flags differ from the suite protocol')
        check(info['stabilize_seconds'] == settings['stabilize_seconds'], 'Stabilization mismatch')
        check(launch['environment']['PORTFOLIO_SEED_USERS'] == str(settings['users'])
              and launch['environment']['MARKET_POLL_INTERVAL_MS'] ==
              str(settings['quote_poll_seconds']*1000), 'Fixture configuration mismatch')
        if not native:
            check(runtime['Stack JARs'], 'Stack runtime artifacts are missing')
        (run/'environment/complete.txt').stat()
        compatible = True
        check(info['status'] == 'completed' and info['postgres_stopped'] is True
              and info['forced_shutdown'] is False and info['oom_kill_delta'] == 0,
              f"Guest outcome: {info['status']}; OOM delta: {info.get('oom_kill_delta')}; "
              f"errors: {info.get('errors')}")
        (guest/'portfolio-after-load.json').stat()
    except issues + (StopIteration,) as exc:
        errors.append(f'Environment or guest verification: {exc}')
    try:
        status = read_json(run/'run.json')
        errors.extend(status['errors'])
        check(status['status'] == 'completed', f"Runner status: {status['status']}")
    except issues as exc:
        errors.append(f'Runner evidence: {exc}')
    completed = not errors and all(phase['status'] == 'completed' for phase in phases.values())
    return dict(candidate, phases=phases, runtime=runtime, failures=errors, compatible=compatible,
                status='completed' if completed else 'failed' if candidate['execution'] == 'finished' else 'incomplete')


COLUMNS = (
    ('ready_seconds', 'App readiness (s)'), ('postgres_seconds', 'PostgreSQL start (s)'),
    ('app_rss_mib', 'Peak app RSS (MiB)'), ('postgres_pss_mib', 'Peak PostgreSQL PSS (MiB)'),
    ('available_mib', 'Min guest MemAvailable (MiB)'), ('samples', 'Guest samples'),
    ('p95_ms', 'Aggregate p95 (ms)'), ('p99_ms', 'Aggregate p99 (ms)'),
    ('dispatch_p99_ms', 'Dispatch p99 (ms)'), ('achieved_rps', 'Completed/s incl. drain'),
    ('offered', 'Scheduled'), ('completed', 'Completed'), ('successful', 'Successful'),
    ('errors', 'Errors incl. timeouts'), ('timeouts', 'Timeouts'), ('unsent', 'Unsent'),
)


def display(value):
    if value is None:
        return 'Unavailable'
    return escape(f'{value:.2f}' if isinstance(value, float) else str(value))


def print_summary(suite, report_path):
    rows = [('Stack', 'Round', 'Status', 'Ready (s)', 'Peak RSS (MiB)',
             'Sustained p99 (ms)', 'Min guest MemAvailable (MiB)')]
    for candidate in suite['candidates']:
        phases = candidate['phases']
        values = [phases[phase].get(metric) if candidate['compatible']
                  and phases[phase]['status'] == 'completed' else None
                  for phase, metric in (('startup', 'ready_seconds'), ('sustained', 'app_rss_mib'),
                                        ('sustained', 'p99_ms'), ('sustained', 'available_mib'))]
        rows.append((LABELS[candidate['id']], str(candidate.get('round', '-')), candidate['status'],
                     *(f'{value:.2f}' if value is not None else '-' for value in values)))
    widths = [max(map(len, column)) for column in zip(*rows)]
    print(f"\nSuite status: {suite['status']}")
    for index, row in enumerate(rows):
        cells = [cell.ljust(width) if column < 3 else cell.rjust(width)
                 for column, (cell, width) in enumerate(zip(row, widths))]
        print(' | '.join(cells))
        if index == 0:
            print('-+-'.join('-' * width for width in widths))
    print(f'Report: {report_path}')


def chart(candidates, phase, key, title):
    rows = [c['phases'][phase] for c in candidates]
    values = [row.get(key) if row['status'] == 'completed' and candidate['compatible'] else None
              for row, candidate in zip(rows, candidates)]
    scale = max((v for v in values if v is not None), default=0) or 1
    label_width = 245 if any('round' in c for c in candidates) else 190
    height = 34*len(values) + 8
    svg = [f'<svg role="img" aria-label="{escape(title)}" viewBox="0 0 640 {height}">']
    for i, (candidate, value) in enumerate(zip(candidates, values)):
        y = 34*i + 25
        svg.append(f'<text x="4" y="{y}">{escape(candidate_label(candidate))}</text>')
        width = 325 * value / scale if value is not None else 0
        if value is not None:
            svg.append(f'<rect x="{label_width}" y="{y-14}" width="{width:.2f}" height="18"/>')
        svg.append(f'<text x="{label_width+8+width:.2f}" y="{y}">{display(value)}</text>')
    return f'<figure><figcaption>{escape(title)}</figcaption>'+''.join(svg)+'</svg></figure>'


def render(suite, root):
    candidates = suite['candidates']
    esc = escape
    settings = suite['protocol']
    version = settings['id'].split('-')[0]
    description = (f'Custom experiment using protocol {version}' if '-custom' in settings['id']
                   else f'Protocol {version}')
    execution_rounds = suite.get('execution_rounds', settings['rounds'])
    introduction = (description + ' with synthetic market prices. '
                    + ('Shortened smoke windows.' if settings['id'].endswith('-preparation')
                       else 'Two sequential rounds per candidate.'))
    limitation = ''
    parts = [f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(suite['id'])} · Framework Benchmarks</title>
<style>
body {{font: 16px system-ui,sans-serif; color:#162739; background:#f7f9fc; max-width:75rem; margin:2rem auto; padding:0 1rem}}
table {{border-collapse:collapse; width:100%; background:white}} th,td {{padding:.5rem; text-align:left; border:1px solid #c9d5df; vertical-align:top}}
pre {{white-space:pre-wrap; overflow-wrap:anywhere}} a {{color:#135b94}} figure {{margin:1rem 0; max-width:43rem}}
figcaption {{font-weight:600}} svg {{width:100%; fill:#162739; background:white}} rect {{fill:#26728e}}
</style>
<body><h1>Framework Benchmarks · {esc(suite['id'])}</h1>
<p>{esc(suite['created_utc'])} · {esc(suite['status'])} · {esc(suite['host'])} / {esc(suite['vm'])}</p>
<p>{introduction} Latency runs from scheduled
client slot to response completion, including dispatch, queueing and SSH transport.
Guest memory reports sampled peaks and minima at roughly 1 Hz. PostgreSQL PSS
sums proportional memory across sampled database processes. MemAvailable estimates
guest headroom. The guest sampler shares the application vCPU. OS caches can remain warm.</p>
<p>{limitation}Successful-request latency from failed or incomplete phases is listed in the table
when independently verified. Charts include completed phases with verified environments.</p>
<p><a href="suite.json">Suite manifest</a></p>
<h2>Comparisons</h2>"""]
    parts.append('<p>These results compare complete application stacks. CoilBase provides '
                 'application structure and persistence integration for Jex and Quarkus. '
                 'The benchmark maintainer is also the CoilBase author.</p>')
    for phase, key, title in [
        ('startup', 'ready_seconds', 'App readiness (s)'),
        ('idle', 'app_rss_mib', 'Idle peak app RSS (MiB)'),
        ('light', 'app_rss_mib', 'Light-load peak app RSS (MiB)'),
        ('sustained', 'p99_ms', 'Sustained aggregate p99 (ms)'),
    ]:
        parts.append(chart(candidates, phase, key, f'{title} · lower is better'))
    if execution_rounds > 1:
        parts.append('<h2>Sustained latency across rounds</h2><table><thead><tr>'
                     '<th scope="col">Candidate</th><th scope="col">p95 spread (ms)</th>'
                     '<th scope="col">p99 spread (ms)</th></tr></thead><tbody>')
        for key in dict.fromkeys(candidate['id'] for candidate in candidates):
            runs = [c for c in candidates if c['id'] == key and c['status'] == 'completed']
            spreads = []
            for metric in ('p95_ms', 'p99_ms'):
                values = [c['phases']['sustained'][metric] for c in runs]
                spreads.append(display(max(values)-min(values) if len(values) == execution_rounds else None))
            parts.append(f'<tr><th scope="row">{esc(LABELS[key])}</th><td>{spreads[0]}</td><td>{spreads[1]}</td></tr>')
        parts.append('</tbody></table>')
    labels = dict(startup='Startup', idle='Idle', light='Light load', warmup='Sustained warm-up',
                  sustained='Sustained measurement')
    for phase in PHASES:
        applicable = (COLUMNS[:2] if phase == 'startup' else COLUMNS[2:6]
                      if phase == 'idle' else COLUMNS[2:])
        if phase != 'startup':
            applicable += (('app_pss_mib', 'Peak app PSS (MiB)'),)
            if phase != 'idle':
                applicable += (('queue_p99_ms', 'Queue p99 (ms)'), ('http_p99_ms', 'HTTP p99 (ms)'))
        if settings.get('guest_cpu_counters') and phase != 'startup':
            applicable += (('guest_cpu_idle_pct', 'Guest CPU idle (%)'), ('guest_cpu_iowait_pct', 'Guest CPU I/O wait (%)'))
        parts.append(f'<h2>{labels[phase]}</h2><table><thead><tr><th scope="col">Metric</th>')
        parts.extend(f'<th scope="col">{esc(candidate_label(c))}</th>' for c in candidates)
        parts.append('</tr></thead><tbody>')
        rows = [c['phases'][phase] for c in candidates]
        parts.append('<tr><th scope="row">Status</th>'+''.join(
            f'<td>{esc(row["status"])}<br>{esc(row.get("reason", ""))}</td>' for row in rows)+'</tr>')
        for key, label in applicable:
            parts.append(f'<tr><th scope="row">{esc(label)}</th>'+''.join(
                f'<td>{display(row.get(key))}</td>' for row in rows)+'</tr>')
        parts.append('</tbody></table>')
    parts.append('<h2>Protocol</h2><p>PostgreSQL 18 Theory A. Each candidate starts with a '
                 'fresh database, fixture and application. Light load runs after idle, '
                 'followed immediately by sustained warm-up and measurement.</p>')
    parts.append('<pre>'+esc(json.dumps(settings, indent=2))+'</pre><h2>Candidates and raw evidence</h2>')
    for candidate in candidates:
        evidence = root/candidate['evidence']
        directory = (f'<a href="{quote(candidate["evidence"])}/">Raw evidence directory</a>'
                     if evidence.is_dir() else 'Raw evidence directory unavailable')
        heading = IMPLEMENTATIONS[candidate['id']]
        if 'round' in candidate:
            heading += f" · Round {candidate['round']}"
        parts.append(f'<h3>{esc(heading)}</h3><p>{esc(candidate["status"])} · {directory}</p>')
        native = NATIVE.get(candidate['id'])
        if native:
            language, _ = native
            runtime_names = (f'{language} build', f'{language} launch')
            build_source = (f'guest/{language.lower()}-build.txt', f'{language} build metadata')
        else:
            runtime_names = ('JDK', 'JVM flags', 'Java launch', 'Stack JARs')
            build_source = ('guest/effective-jvm-flags.txt', 'Effective JVM flags')
        for name in ('Host', 'Guest', 'VM', 'Guest memory', 'Guest swap', 'PostgreSQL', *runtime_names):
            parts.append(f'<p><strong>{name}</strong><br>{display(candidate["runtime"].get(name))}</p>')
        links = []
        sources = [('environment/artifacts.txt', 'Bundle hashes'),
                   ('guest/postgres-settings.txt', 'Effective PostgreSQL settings'),
                   build_source,
                   ('guest/samples.jsonl', 'Guest samples'),
                   ('load.json', 'Sustained slot observations')]
        if 'fixture_sha256' in settings:
            sources.append(('inputs.json', 'Fixture and workload hashes'))
        for filename, label in sources:
            target = evidence/filename
            links.append(f'<a href="{quote(target.relative_to(root).as_posix())}">{label}</a>'
                         if target.is_file() else f'{label} unavailable')
        parts.append('<p>'+' · '.join(links)+'</p>')
        if candidate['failures']:
            parts.append('<ul>'+''.join(f'<li>{esc(error)}</li>' for error in candidate['failures'])+'</ul>')
    parts.append('</body></html>')
    return '\n'.join(parts)+'\n'


def artifact_hashes(path):
    hashes = {}
    for line in path.read_text().splitlines():
        entry = re.fullmatch(r'([0-9a-f]{64}) [ *](.+)', line)
        if entry:
            digest, name = entry.groups()
            check(name not in hashes, f'Duplicate artifact hash for {name}')
            hashes[name] = digest
    check(hashes, 'No captured artifact hashes')
    return hashes


def verify_round_artifacts(root, candidates):
    def fail(run, reason):
        run['failures'].append('Cross-round artifact verification: ' + reason)
        run['compatible'] = False
        run['status'] = 'failed'

    for key in dict.fromkeys(run['id'] for run in candidates):
        verified = []
        for run in candidates:
            if run['id'] != key or not run['compatible']:
                continue
            try:
                hashes = artifact_hashes(root/run['evidence']/'environment/artifacts.txt')
            except (OSError, ValueError) as exc:
                fail(run, str(exc))
            else:
                verified.append((run, hashes))
        if len(verified) != 2:
            continue
        (first, before), (second, after) = verified
        changed = sorted(name for name in before.keys() | after.keys()
                         if before.get(name) != after.get(name))
        if changed:
            reason = 'Bundle hashes differ between rounds for ' + ', '.join(changed)
            fail(first, reason)
            fail(second, reason)


def benchmark_logo_svg(x, y):
    """Render the 76 × 76 benchmark chip at the given position."""
    return (
        f'<g transform="translate({x} {y})" aria-hidden="true">'
        '<path d="M24 2v10 M38 2v10 M52 2v10 M24 64v10 M38 64v10 M52 64v10 '
        'M2 24h10 M2 38h10 M2 52h10 M64 24h10 M64 38h10 M64 52h10" '
        'stroke="#12283e" stroke-width="4" stroke-linecap="round"/>'
        '<rect x="8" y="8" width="60" height="60" rx="8" fill="#12283e"/>'
        '<rect x="13" y="13" width="50" height="50" rx="5" fill="none" '
        'stroke="#85c5cb" stroke-opacity=".7"/>'
        '<text x="19" y="45" font-size="33" font-weight="700" fill="#ffffff">1</text>'
        '<g fill="#85c5cb">'
        '<rect x="39" y="37" width="5" height="8" rx="1"/>'
        '<rect x="46" y="32" width="5" height="13" rx="1"/>'
        '<rect x="53" y="26" width="5" height="19" rx="1"/>'
        '<text x="38" y="58" text-anchor="middle" font-size="14" font-weight="700">vCPU</text>'
        '</g></g>'
    )


def featured_panel_geometry(candidate_count, rounds):
    row_pitch = 39 if candidate_count == 5 else 48
    last_bar_bottom = 52 + (candidate_count - 1) * row_pitch + (rounds - 1) * 20 + 14
    panel_height = max(254, last_bar_bottom + 12)
    return row_pitch, panel_height


def featured_svg(suite):
    """Render a completed measurement suite using the same validated rows as HTML."""
    settings = suite['protocol']
    if suite['status'] != 'completed' or settings['id'].endswith('-preparation'):
        return None
    runs = suite['candidates']
    keys = [key for key in LABELS if any(run['id'] == key for run in runs)]
    metrics = (
        ('App readiness (s)', 'startup', 'ready_seconds', 'lower'),
        ('Sampled peak app RSS (MiB)', 'sustained', 'app_rss_mib', 'lower'),
        ('Sustained p99 latency (ms)', 'sustained', 'p99_ms', 'lower'),
        ('Min guest MemAvailable (MiB)', 'sustained', 'available_mib', 'higher'),
    )
    debian = all('Debian GNU/Linux 13' in run['runtime'].get('Guest', '') for run in runs)
    ubuntu = all('Ubuntu' in run['runtime'].get('Guest', '') for run in runs)
    os_name = 'Debian 13' if debian else 'Ubuntu' if ubuntu else 'Linux'
    postgres = settings.get('postgres_version') or '18'
    rounds = settings.get('rounds', 1)
    runtimes = ['HotSpot 27'] if any(key not in NATIVE for key in keys) else []
    runtimes.extend(language for key, (language, _) in NATIVE.items() if key in keys)
    runtime = ', '.join(runtimes)
    if len(runtimes) == 2:
        runtime = ' and '.join(runtimes)
    elif len(runtimes) == 3:
        runtime = f'{runtimes[0]}, {runtimes[1]} and {runtimes[2]}'
    rate = f"{settings['sustained_rate']:g}"
    subtitle_size = 23
    subtitle_fit = ''
    if '-custom' in settings['id']:
        digest = suite['configuration_sha256'][:12]
        runtime += f' · Custom experiment · {digest}'
        # Allow for fallback fonts beyond the 881 px Arial width of the fixed
        # text at 23 px. The variable fields contain mostly digits and hex.
        estimated_width = 900 + 14 * (len(str(postgres)) + len(runtime) + len(rate) - 26)
        subtitle_size = min(subtitle_size, math.floor(subtitle_size * 1036 / estimated_width))
        if subtitle_size < 23:
            fitted_width = estimated_width * subtitle_size / 23
            subtitle_fit = f' textLength="{fitted_width:.2f}" lengthAdjust="spacingAndGlyphs"'
    elif len(runtimes) == 3:
        subtitle_size = 21
    subtitle = f'{os_name} · 1 vCPU · 512 MiB · PostgreSQL {postgres} · {runtime}'
    subtitle += f' · {rate} RPS sustained'
    colors = ('#176b76', '#6844a5')
    row_pitch, panel_height = featured_panel_geometry(len(keys), rounds)
    extra_height = panel_height - 254
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 {760 + 2 * extra_height}" '
             'role="img" aria-labelledby="title desc">',
             '<title id="title">Framework Benchmarks</title>',
             '<desc id="desc">Readiness, application RSS, latency and guest memory headroom '
             'for each recorded run. Lower is better for readiness time, application RSS and latency. '
             'Higher is better for guest memory headroom.</desc>',
             f'<rect width="1200" height="{760 + 2 * extra_height}" fill="#f0f5fa"/>',
             '<g font-family="Arial, Helvetica, sans-serif" fill="#12283e">',
             benchmark_logo_svg(36, 24),
             '<text x="128" y="58" font-size="39" font-weight="700">Framework Benchmarks</text>',
             f'<text x="128" y="94" font-size="{subtitle_size}"{subtitle_fit}>{escape(subtitle)}</text>']
    for index in range(rounds):
        x = 36 + index * 145
        parts.append(f'<rect x="{x}" y="114" width="20" height="20" fill="{colors[index]}"/>'
                     f'<text x="{x+30}" y="131" font-size="20">Round {index+1}</text>')
    for index, (title, phase, metric, direction) in enumerate(metrics):
        x, y = 36 + index % 2 * 574, 152 + index // 2 * (panel_height + 16)
        parts.append(f'<rect x="{x}" y="{y}" width="554" height="{panel_height}" rx="12" fill="white"/>'
                     f'<text x="{x+20}" y="{y+34}" font-size="24" font-weight="700">{title}</text>'
                     f'<text x="{x+534}" y="{y+34}" font-size="18" text-anchor="end">'
                     f'{direction} is better</text>')
        scale = max(run['phases'][phase][metric] for run in runs) or 1
        for row, key in enumerate(keys):
            top = y + 52 + row * row_pitch
            parts.append(f'<text x="{x+20}" y="{top+22}" font-size="20">{LABELS[key]}</text>')
            for run in (run for run in runs if run['id'] == key):
                value = run['phases'][phase][metric]
                order = run.get('round', 1) - 1
                bar_y = top + order * 20
                width = 229 * value / scale
                parts.append(f'<rect x="{x+238}" y="{bar_y}" width="{width:.2f}" height="14" '
                             f'fill="{colors[order]}"/>'
                             f'<text x="{x+245+width:.2f}" y="{bar_y+13}" font-size="18">{value:.2f}</text>')
    # Preserve the Arial advances so fallback fonts cannot close the footer gap.
    parts.extend([
        f'<text x="36" y="{710 + 2 * extra_height}" font-size="19" textLength="780.46" lengthAdjust="spacingAndGlyphs">'
        'Memory uses sampled peaks and minima. '
        'p99 includes client scheduling and SSH transport.</text>',
        f'<text x="36" y="{738 + 2 * extra_height}" font-size="19">Complete application stacks. '
        + ('Jex uses CoilBase' if suite.get('rust_comparison') else 'Jex and Quarkus use CoilBase')
        + ' for structure and persistence integration.</text>',
        '<a href="https://github.com/PVRLabs/framework-benchmarks">',
        f'<text x="1164" y="{710 + 2 * extra_height}" text-anchor="end" font-size="16" fill-opacity=".8" '
        'textLength="321.91" lengthAdjust="spacingAndGlyphs">'
        'github.com/PVRLabs/framework-benchmarks</text></a>',
        '</g></svg>',
    ])
    return '\n'.join(parts) + '\n'


def featured_overview_svg(suite):
    """Add a two-round mean RSS summary above the full v3 comparison chart."""
    chart = featured_svg(suite)
    if chart is None:
        return None
    if suite['protocol']['id'] != 'v3':
        raise ValueError('Expected a completed standard v3 comparison')
    names = {candidate['id']: LABELS[candidate['id']] for candidate in suite['candidates']}
    rows = math.ceil(len(names) / 4)
    panel_height = 228 + (rows - 1) * 86
    _, detail_panel_height = featured_panel_geometry(len(names), suite['protocol']['rounds'])
    chart_height = 760 + 2 * (detail_panel_height - 254)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 {panel_height + chart_height}" '
        'role="img" aria-labelledby="overview-title overview-description">',
        '<title id="overview-title">Framework Benchmarks · Protocol v3</title>',
        '<desc id="overview-description">Mean peak application RSS at 100 RPS and the full '
        'two-round comparison of readiness, memory and latency.</desc>',
        f'<rect width="1200" height="{panel_height + chart_height}" fill="#f0f5fa"/>',
        '<g font-family="Arial, Helvetica, sans-serif" fill="#12283e">',
        benchmark_logo_svg(36, 12),
        '<text x="128" y="48" font-size="35" font-weight="700">Framework Benchmarks · Protocol v3</text>',
        '<text x="128" y="82" font-size="23">Mean sampled peak app RSS at 100 RPS</text>',
    ]
    for index, (candidate, name) in enumerate(names.items()):
        values = [run['phases']['sustained']['app_rss_mib']
                  for run in suite['candidates'] if run['id'] == candidate]
        if len(values) != 2:
            raise ValueError('Expected two runs per v3 candidate')
        x = 36 + index % 4 * 286
        y = 106 + index // 4 * 86
        parts.extend([
            f'<rect x="{x}" y="{y}" width="270" height="74" rx="12" fill="white"/>',
            f'<text x="{x+16}" y="{y+28}" font-size="20">{name}</text>',
            f'<text x="{x+16}" y="{y+57}" font-size="24" font-weight="700">{sum(values)/len(values):.1f} MiB</text>',
        ])
    parts.extend([
        f'<text x="36" y="{panel_height-19}" font-size="19">512 MiB VM, 1 vCPU, colocated PostgreSQL 18.7, '
        'TLS disabled. Averages across two rounds.</text>',
        '</g>',
        f'<svg y="{panel_height}" width="1200" height="{chart_height}" viewBox="0 0 1200 {chart_height}" aria-labelledby="title desc">',
        chart.split('\n', 1)[1].rstrip(),
        '</svg>',
    ])
    return '\n'.join(parts) + '\n'


def regenerate(path, refresh=False):
    suite = read_json(path)
    entries = suite['candidates']
    settings = suite.get('protocol', {})
    protocol_id = settings.get('id', '')
    check(protocol_id.removesuffix('-preparation') in ('v2', 'v2-custom', 'v3', 'v3-custom'),
          'Historical results require the benchmark-v1 tagged implementation')
    version = protocol_id.split('-')[0]
    config = benchmark_config.validate({key: settings[key] for key in benchmark_config.STANDARD
                                        if key in settings})
    check(suite.get('configuration_sha256') == benchmark_config.sha256(config),
          'JVM configuration hash mismatch')
    expected_settings = protocol(protocol_id.endswith('-preparation'), config=config,
                                 version=version)
    check(settings == expected_settings, f'Manifest settings differ from protocol {version}')
    stacks = suite_stacks(suite.get('go_comparison'), suite.get('rust_comparison'), suite.get('selection'))
    rounds = suite.get('execution_rounds', settings['rounds'])
    expected_rounds = 1 if 'selection' in suite and protocol_id.endswith('-preparation') else settings['rounds']
    check(rounds == expected_rounds, 'Invalid number of execution rounds')
    roster = [(number, key) for number in range(1, rounds+1) for key in stacks]
    candidates = {(c.get('round'), c['id']): c for c in entries}
    check(len(entries) == len(roster) and candidates.keys() == set(roster),
          f'Expected one entry per candidate in each protocol {version} round')
    for number, key in roster:
        check(candidates[number, key]['evidence'] == f'{round_path(number)}/{key}',
              f'Unexpected protocol {version} evidence directory')
    suite['candidates'] = [inspect_candidate(path.parent, candidates[key], settings) for key in roster]
    verify_round_artifacts(path.parent, suite['candidates'])
    if suite['candidates']:
        runs = [run for run in suite['candidates'] if run['compatible']]
        inventories = [read_json(path.parent/run['evidence']/'inputs.json') for run in runs]
        if inventories and any(inventory != inventories[0] for inventory in inventories[1:]):
            for run in runs:
                run['failures'].append('Fixture or workload inputs differ across the suite')
                run['compatible'] = False
                run['status'] = 'failed'
    statuses = {c['status'] for c in suite['candidates']}
    suite['status'] = ('completed' if statuses == {'completed'} else
                       'failed' if 'failed' in statuses else 'incomplete')
    if refresh:
        persist(path, suite)
    (path.parent/'report.html').write_text(render(suite, path.parent), encoding='utf-8')
    featured = path.parent/'featured.svg'
    svg = (featured_overview_svg(suite) if settings['id'] == 'v3' and 'selection' in suite
           else featured_svg(suite))
    if svg is None:
        featured.unlink(missing_ok=True)
    else:
        featured.write_text(svg, encoding='utf-8')
    return suite


def verify_guest_storage(vm, guest_root):
    check(Path(guest_root).is_absolute(), 'Guest run root must be an absolute path')
    command = [str(runner.VM), 'exec', vm]
    try:
        subprocess.run([*command, 'mkdir', '-p', '--', guest_root], check=True, timeout=30)
        filesystem = subprocess.check_output(
            [*command, 'findmnt', '-n', '-o', 'FSTYPE', '-T', guest_root],
            text=True, timeout=30).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(f'Cannot verify guest evidence storage at {guest_root}: {exc}') from exc
    check(filesystem in {'ext4', 'xfs', 'btrfs'},
          f'Guest evidence needs a disk-backed filesystem at {guest_root}. '
          f'Found {filesystem or "no mount"}. Use /var/tmp/fb-runs on the Debian guest.')


def run_suite(output, bundles, vm, guest_root, preparation=False, config_path=None, fail_fast=False,
              go_comparison=False, rust_comparison=False, *, version='v2', selection=None):
    stacks = suite_stacks(go_comparison, rust_comparison, selection)
    check(bundles.keys() == stacks.keys(), 'Expected exactly one bundle for each of: ' + ', '.join(stacks))
    fixture = runner.FIXTURE/'data/quotes-2026-09-30.csv'
    check(hashlib.sha256(fixture.read_bytes()).hexdigest() == PUBLIC_FIXTURE_SHA256,
          'The suite requires the public synthetic replay fixture')
    config = benchmark_config.load(config_path)
    settings = protocol(preparation, config=config, version=version)
    host = platform.node()
    check(platform.system() == 'Linux', 'Run the suite on a Linux host')
    verify_guest_storage(vm, guest_root)
    output.mkdir(parents=True, exist_ok=False)
    candidates = [dict(id=key, stack=stacks[key], bundle=bundles[key], evidence=key, execution='pending',
                       status='incomplete', phases={phase: {'status': 'incomplete'} for phase in PHASES},
                       failures=[])
                  for key in stacks]
    execution_rounds = 1 if preparation and selection is not None else settings['rounds']
    if 'rounds' in settings:
        candidates = [dict(candidate, round=number,
                           evidence=f"{round_path(number)}/{candidate['id']}")
                      for number in range(1, execution_rounds+1) for candidate in candidates]
    manifest = output/'suite.json'
    suite = dict(id=output.name, created_utc=datetime.now(timezone.utc).isoformat(),
                 host=host, vm=vm, protocol=settings, candidates=candidates, status='incomplete')
    if config is not None:
        suite['configuration_sha256'] = benchmark_config.sha256(config)
    if go_comparison:
        suite['go_comparison'] = True
    if rust_comparison:
        suite['rust_comparison'] = True
    if selection is not None:
        suite['selection'] = list(stacks)
        suite['execution_rounds'] = execution_rounds
    persist(manifest, suite)

    def interrupted(signum, frame):
        raise KeyboardInterrupt

    previous = signal.signal(signal.SIGTERM, interrupted)
    try:
        for index, candidate in enumerate(candidates):
            key = candidate['id']
            evidence = Path(candidate['evidence'])
            guest_dir = Path(guest_root)/output.name/evidence.parent
            args = ['--vm', vm, '--guest-run-root', str(guest_dir),
                    '--candidate', key, '--bundle', candidate['bundle'], '--output', str(output/evidence),
                    '--suite-light-seconds', str(settings['light_seconds']),
                    '--warmup-seconds', str(settings['warmup_seconds']),
                    '--duration-seconds', str(settings['sustained_seconds']),
                    '--rate', str(settings['sustained_rate']), '--workers', str(settings['workers'])]
            args.append('--require-debian-13')
            if version == 'v3':
                args.append('--require-postgres-v3')
            if preparation:
                args.append('--preparation')
            candidate['execution'] = 'running'
            persist(manifest, suite)
            print(f'Running {candidate_label(candidate)}', flush=True)
            try:
                failed = runner.main(args, jvm_config=config) if config is not None else runner.main(args)
                status_path = output/evidence/'run.json'
                if status_path.exists() and read_json(status_path).get('interrupted'):
                    candidate['execution'] = 'interrupted'
                    break
            except KeyboardInterrupt:
                candidate['execution'] = 'interrupted'
                break
            except Exception as exc:
                candidate['execution_errors'] = [repr(exc)]
            else:
                if failed:
                    candidate['execution_errors'] = ['Candidate runner exited unsuccessfully']
            candidate['execution'] = 'finished'
            # Checkpoint each candidate while preserving pending runs.
            candidates[index] = inspect_candidate(output, candidate, settings)
            persist(manifest, suite)
            if fail_fast and candidates[index]['status'] != 'completed':
                print(f"Stopping after {candidate_label(candidate)}: {candidates[index]['failures']}", flush=True)
                break
    finally:
        signal.signal(signal.SIGTERM, previous)
        persist(manifest, suite)
        result = regenerate(manifest, refresh=True)
        print_summary(result, manifest.with_name('report.html'))
    return result['status'] != 'completed'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    run = commands.add_parser('run')
    run.add_argument('--output', type=Path, required=True)
    run.add_argument('--vm', default='fb-512')
    run.add_argument('--guest-run-root', default='/var/tmp/fb-runs')
    run.add_argument('--bundle', action='append', required=True, metavar='CANDIDATE=/GUEST/PATH')
    run.add_argument('--config', type=Path, help='JSON configuration for a custom experiment')
    run.add_argument('--fail-fast', action='store_true', help='Stop after the first unsuccessful candidate')
    run.add_argument('--preparation', action='store_true')
    run.add_argument('--protocol', choices=('v2', 'v3'), default='v3',
                     help='Measurement protocol. v3 requires PostgreSQL ssl=off')
    comparison = run.add_mutually_exclusive_group()
    comparison.add_argument('--go-comparison', action='store_true', help='Compare Go with Jex, Quarkus and Spring Boot')
    comparison.add_argument('--rust-comparison', action='store_true', help='Compare Rust, Go, Jex and Spring Boot')
    report = commands.add_parser('report')
    report.add_argument('manifest', type=Path)
    args = parser.parse_args()
    if args.command == 'report':
        try:
            regenerate(args.manifest)
        except ValueError as exc:
            report.error(str(exc))
        print(args.manifest.parent/'report.html')
        return 0
    selection = None if args.protocol == 'v2' or args.go_comparison or args.rust_comparison else [
        item.partition('=')[0] for item in args.bundle]
    try:
        stacks = suite_stacks(args.go_comparison, args.rust_comparison, selection)
    except ValueError as exc:
        run.error(str(exc))
    bundles = {}
    for item in args.bundle:
        key, sep, bundle = item.partition('=')
        if not sep or key not in stacks or key in bundles or not Path(bundle).is_absolute():
            run.error(f'invalid or duplicate candidate bundle: {item}')
        bundles[key] = bundle
    if bundles.keys() != stacks.keys():
        run.error('Expected exactly one bundle for each of: ' + ', '.join(stacks))
    try:
        return run_suite(args.output, bundles, args.vm, args.guest_run_root,
                         args.preparation, args.config, args.fail_fast, args.go_comparison, args.rust_comparison,
                         version=args.protocol, selection=selection)
    except ValueError as exc:
        run.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
