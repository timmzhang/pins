"""Source resources stay independent of the entry symlink, cwd and user data."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from unittest import mock
from test_core import PinsTestCase, pins

REPO = Path(__file__).resolve().parent.parent


def copy_source(destination):
    for name in ('pins.py', 'board_html.py', 'insights.py', 'browser_runtime.py',
                 'install_setup.py', 'version.txt'):
        shutil.copyfile(REPO / name, destination / name)
    for name in ('assets', 'skills'):
        shutil.copytree(REPO / name, destination / name)


class TestRuntimeResources(PinsTestCase):
    def test_resource_path_uses_module_directory(self):
        with mock.patch.object(pins, '_SCRIPT_REALPATH', '/source/pins.py'):
            self.assertEqual(pins._resource_path('assets', 'cli-icons', 'codex.png'),
                             '/source/assets/cli-icons/codex.png')
            self.assertEqual(pins.PINS_DIR, self.tmp)

    def test_source_entry_symlink_from_unrelated_cwd(self):
        source = Path(self.tmp) / 'source with spaces'
        source.mkdir()
        copy_source(source)
        entry = Path(self.tmp) / 'pins-alias'
        entry.symlink_to(source / 'pins.py')
        data = Path(self.tmp) / 'user-data'
        result = subprocess.run([sys.executable, str(entry), '--version'], cwd=self.tmp,
            env=dict(os.environ, PINS_DIR=str(data), PINS_NO_UI='1'),
            capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), 'Pins ' + (source / 'version.txt').read_text().strip())
        script = '''
import pins, json
assert pins.board_vendor_asset('mermaid-11.16.0.min.js')
for name in ('pdf.min.mjs', 'cmaps/Adobe-GB1-UCS2.bcmap',
             'standard_fonts/LiberationSans-Regular.ttf', 'wasm/openjpeg.wasm'):
    assert pins.board_vendor_asset('pdfjs-6.3.289/' + name), name
assert pins.board_vendor_asset('../pins.py') is None
assert pins.board_vendor_asset('pdfjs-6.3.289/cmaps/../pdf.min.mjs') is None
print(json.dumps([pins._resource_path(), pins.PINS_DIR]))
'''
        result = subprocess.run([sys.executable, '-c', script], cwd=self.tmp,
            env=dict(os.environ, PYTHONPATH=str(source), PINS_DIR=str(data)),
            capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [str(source.resolve()), str(data)])
