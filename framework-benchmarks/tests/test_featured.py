import importlib
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1]/'scripts'), *sys.path]):
    suite = importlib.import_module('colocated-suite')


class FeaturedTest(unittest.TestCase):
    def test_complete_rounds_and_labels(self):
        runs = [
            dict(id=key, round=round_number, runtime={'Guest': 'Debian GNU/Linux 13'},
                 phases={'startup': {'ready_seconds': 1 + round_number},
                         'sustained': {'app_rss_mib': 142 + round_number,
                                       'p99_ms': 11 + round_number,
                                       'available_mib': 160 + round_number}})
            for round_number in (1, 2) for key in suite.LABELS
        ]
        data = dict(status='completed', protocol=suite.protocol(version='v3'), candidates=runs)
        reference = dict(data, reference_release='v3.1')
        for means_only in (False, True):
            self.assertIn('Framework Benchmarks · v3.1', suite.featured_svg(reference, means=means_only))
        self.assertNotIn('v3.1', suite.featured_svg(data))
        self.assertEqual(reference['protocol']['id'], 'v3')
        means = suite.featured_svg(data, means=True)
        ElementTree.fromstring(means)
        self.assertIn('Two-round mean', means)
        for value in ('2.50', '143.50', '12.50', '161.50'):
            self.assertEqual(means.count(f'>{value}</text>'), len(suite.LABELS))
        self.assertIsNone(suite.featured_svg(dict(data, candidates=runs[:-1]), means=True))
        svg = suite.featured_svg(data)
        self.assertEqual(svg, suite.featured_svg(data))
        document = ElementTree.fromstring(svg)
        namespace = {'svg': 'http://www.w3.org/2000/svg'}
        self.assertIsNotNone(document.find('.//svg:g[@transform="translate(36 24)"]', namespace))
        link = document.find('.//svg:a', namespace)
        self.assertEqual(link.attrib['href'], 'https://github.com/PVRLabs/framework-benchmarks')
        labels = [element.text for element in document.findall('.//svg:text', namespace)]
        panels = [r for r in document.findall('.//svg:rect', namespace) if r.get('width') == '554']
        self.assertEqual(len(panels), 4)
        bars = [r for r in document.findall('.//svg:rect', namespace) if r.get('height') == '14']
        self.assertEqual(len(bars), 4 * len(runs))
        for panel, start in zip(panels, range(0, len(bars), len(runs))):
            with self.subTest(panel=panel.attrib):
                top = int(panel.attrib['y'])
                bottom = top + int(panel.attrib['height'])
                for bar in bars[start:start+len(runs)]:
                    self.assertGreaterEqual(int(bar.attrib['y']), top)
                    self.assertLess(int(bar.attrib['y']) + int(bar.attrib['height']), bottom)
        for upper, lower in zip(panels[:2], panels[2:]):
            self.assertLess(int(upper.attrib['y']) + int(upper.attrib['height']), int(lower.attrib['y']))
        for heading in ('App readiness (s)', 'Sampled peak app RSS (MiB)',
                        'Sustained p99 latency (ms)', 'Min guest MemAvailable (MiB)'):
            self.assertEqual(labels.count(heading), 1)
        self.assertEqual(labels.count('Framework Benchmarks'), 1)
        self.assertEqual(len(document.findall('.//svg:g[@aria-hidden="true"]', namespace)), 1)
        self.assertIsNone(document.find('.//svg:svg', namespace))
        self.assertNotIn('Mean sampled peak app RSS at 100 RPS', labels)
        self.assertTrue(any("100 RPS sustained" in label for label in labels))
        self.assertTrue(any("HotSpot 27, Go and Rust" in label for label in labels))
        native = dict(data, candidates=[run for run in runs if run['id'] in ('go-net-http', 'rust-axum')])
        self.assertIn('Go and Rust', suite.featured_svg(native))
        self.assertNotIn('HotSpot', suite.featured_svg(native))
        custom = dict(suite.benchmark_config.STANDARD, jvm=['-Xmx90m'])
        digest = suite.benchmark_config.sha256(custom)
        custom_svg = suite.featured_svg(dict(data, protocol=suite.protocol(config=custom),
                                             configuration_sha256=digest))
        self.assertIn(f'Custom experiment · {digest[:12]}', custom_svg)
        self.assertNotIn("Database readiness (s)", labels)
        for label in ('Jex + Jdbi', 'Quarkus + Jdbi', 'Spring Boot + JDBC', 'Micronaut Data JDBC'):
            self.assertEqual(labels.count(label), 4)
        for value in ('2.00', '3.00', '143.00', '144.00', '12.00', '13.00', '161.00', '162.00'):
            self.assertEqual(labels.count(value), len(suite.LABELS))
        for status in ('incomplete', 'failed'):
            self.assertIsNone(suite.featured_svg(dict(data, status=status)))
        self.assertIsNone(suite.featured_svg(dict(data, protocol=suite.protocol(True))))

    def test_guest_storage_rejects_tmpfs(self):
        with patch.object(suite.subprocess, 'run'), patch.object(
                suite.subprocess, 'check_output', return_value='ext4\n') as find_mount:
            suite.verify_guest_storage('vm', '/var/tmp/fb-runs')
            self.assertEqual(find_mount.call_args.args[0][-2:], ['-T', '/var/tmp/fb-runs'])
            find_mount.return_value = 'tmpfs\n'
            with self.assertRaisesRegex(ValueError, 'Found tmpfs'):
                suite.verify_guest_storage('vm', '/tmp/fb-runs')
