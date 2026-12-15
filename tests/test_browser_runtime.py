import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import browser_runtime
import pins


class TestBrowserRuntime(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def executable(self, relative, stamp=1):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('#!/bin/sh\nprintf "Chrome 152.0.7977.42\\n"\n')
        path.chmod(0o755)
        os.utime(path, (stamp, stamp))
        return str(path)

    def test_discovery_selects_latest_executable_and_reports_locations(self):
        self.executable('.cache/pins-headless-chrome/old/bin/chrome-headless-shell')
        latest = self.executable('Library/Caches/ms-playwright/new/bin/chrome-headless-shell', 3)
        bad = self.executable('.cache/puppeteer/chrome-headless-shell/new/bin/chrome-headless-shell', 4)
        os.chmod(bad, 0o644)
        self.executable('.cache/pins-headless-chrome/too/very/deep/bin/chrome-headless-shell', 5)
        with mock.patch.dict(os.environ, {'HOME': str(self.root), 'PINS_HEADLESS_CHROME': ''}):
            exe, paths = browser_runtime.probe_headless_browser()
        self.assertEqual(exe, latest)
        self.assertTrue(any(r['path'] == bad and not r['hit'] for r in paths))

    def test_puppeteer_installed_cache_layout_is_discovered(self):
        installed = self.executable(
            '.cache/pins-headless-chrome/chrome-headless-shell/'
            'mac_arm-156.0.8078.47/chrome-headless-shell-mac-arm64/chrome-headless-shell')
        with mock.patch.dict(os.environ, {'HOME': str(self.root), 'PINS_HEADLESS_CHROME': ''}):
            exe, _ = browser_runtime.probe_headless_browser()
        self.assertEqual(exe, installed)

    def test_launcher_finds_fresh_download_in_puppeteer_layout(self):
        cache = self.root / '.cache/pins-headless-chrome/chrome-headless-shell/mac_arm-test/chrome-headless-shell-mac-arm64'
        fake_bin = self.root / 'fake-bin'
        fake_bin.mkdir()
        npx = fake_bin / 'npx'
        npx.write_text(
            '#!' + sys.executable + '\nfrom pathlib import Path\n'
            'p = Path(' + repr(str(cache / 'chrome-headless-shell')) + ')\n'
            'p.parent.mkdir(parents=True, exist_ok=True)\n'
            'p.write_text(' + repr('#!/bin/sh\nprintf "Chrome fresh\\n"\n') + ')\n'
            'p.chmod(0o755)\n')
        npx.chmod(0o755)
        env = dict(os.environ, HOME=str(self.root), PINS_HEADLESS_CHROME='',
                   PATH=str(fake_bin) + os.pathsep + os.environ['PATH'])
        result = subprocess.run(
            ['bash', str(Path(pins.__file__).parent / 'scripts/headless-chrome.sh'), '--version'],
            env=env, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Chrome fresh', result.stdout)

    def test_invalid_explicit_override_does_not_fall_back_or_install(self):
        self.executable('.cache/pins-headless-chrome/v/bin/chrome-headless-shell')
        missing = str(self.root / 'missing')
        with mock.patch.dict(os.environ, {'HOME': str(self.root), 'PINS_HEADLESS_CHROME': missing}), \
                mock.patch.object(subprocess, 'run', side_effect=AssertionError('read only')):
            exe, paths = browser_runtime.probe_headless_browser()
        self.assertEqual(exe, '')
        self.assertEqual(paths, [{'where': 'PINS_HEADLESS_CHROME', 'path': missing, 'hit': False}])

    def test_launcher_uses_same_explicit_path(self):
        exe = self.executable('browser with spaces')
        env = dict(os.environ, PINS_HEADLESS_CHROME=exe)
        result = subprocess.run(['bash', str(Path(pins.__file__).parent / 'scripts/headless-chrome.sh'), '--version'],
                                env=env, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('152.0.7977.42', result.stdout)

    def test_missing_browser_is_optional_and_driver_remains_ready(self):
        with mock.patch.object(pins, 'probe_headless_browser', return_value=('', [])), \
                mock.patch.object(pins, '_diag_cli_version', side_effect=AssertionError('no browser')):
            cat = pins._diag_browser_environment()
        self.assertEqual(cat['state'], 'warn')
        self.assertEqual([r['state'] for r in cat['items']], ['warn', 'ok'])
        self.assertIn('--path ~/.cache/pins-headless-chrome', cat['items'][0]['cmd'])
        self.assertIn('阅读不受影响', cat['items'][0]['impact'])
        self.assertEqual(pins._diag_counts_for([], [cat])['env_bad'], {'err': 0, 'warn': 1})

    def test_missing_driver_is_optional_and_can_be_repaired(self):
        with mock.patch.object(pins, '__file__', str(self.root / 'pins.py')), \
                mock.patch.object(pins, 'probe_headless_browser', return_value=('/browser', [])):
            cat = pins._diag_browser_environment(versions=False)
            self.assertEqual(cat['state'], 'warn')
            self.assertEqual(cat['items'][1]['state'], 'warn')
            self.assertIn('更新仓库', cat['items'][1]['fix'])
            self.executable('scripts/headless-chrome.sh')
            path = self.root / 'tests/test_board_e2e.py'
            path.parent.mkdir()
            path.write_text('# driver')
            repaired = pins._diag_browser_environment(versions=False)
        self.assertEqual(repaired['state'], 'ok')

    def test_browser_version_retains_all_four_components(self):
        exe = self.executable('browser')
        with mock.patch.object(pins, 'probe_headless_browser', return_value=(exe, [])):
            cat = pins._diag_browser_environment()
            self.assertEqual(cat['items'][0]['version'], '152.0.7977.42')
            with mock.patch.object(pins, '_diag_cli_version', side_effect=AssertionError('no subprocess')):
                self.assertEqual(pins._diag_browser_environment(versions=False)['state'], 'ok')
