"""版の切り替えと版上げの書き込み失敗を、一時コピーで再現する。"""
from contextlib import redirect_stderr
from datetime import datetime
from io import StringIO
import os
from pathlib import Path
import runpy
import shutil
import sys
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class SwitchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for folder in ('tools', 'data'):
            shutil.copytree(ROOT / folder, self.root / folder)
        self.paths = ('index.html', 'guide.html', 'README.md', 'docs/walkthrough.md',
                      'tests/guide_cache.py', 'version.json')
        for name in self.paths:
            (self.root / name).parent.mkdir(exist_ok=True)
            shutil.copy(ROOT / name, self.root / name)
        for f in (ROOT / 'guide').glob('v*/*.webp'):
            path = self.root / f.relative_to(ROOT)
            path.parent.mkdir(exist_ok=True, parents=True)
            path.touch()
        sys.path.insert(0, str(self.root / 'tools'))
        self.addCleanup(sys.path.pop, 0)

    def snapshot(self):
        return {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob('*')
                if p.is_file() and '__pycache__' not in p.parts}

    def run_tool(self, release):
        path = self.root / 'tools' / ('release.py' if release else 'aisho.py')
        old = '2026-12-27'
        new = '2026-12-31'
        target = new if f'"id":"{old}"' in (self.root / 'index.html').read_text() else old
        args = ['vTestRollback', 'テスト'] if release else [target]
        with patch.object(sys, 'argv', [str(path), *args]), patch('datetime.datetime') as clock:
            clock.now.return_value = datetime(2099, 1, 1)
            runpy.run_path(str(path), run_name='__main__')

    def test_rollback(self):
        # 最後のファイルを置き換える時だけ失敗。先に置き換えた全ファイルの内容も戻る。
        for release in (False, True):
            with self.subTest(release=release):
                before = self.snapshot()
                replace = os.replace
                target = self.root / ('version.json' if release else 'guide.html')
                def fail_last(src, dest):
                    if Path(dest) == target:
                        raise OSError('書き込み中断')
                    return replace(src, dest)
                with patch('os.replace', fail_last), self.assertRaisesRegex(OSError, '書き込み中断'):
                    self.run_tool(release)
                self.assertEqual(self.snapshot(), before)

    def test_release_without_image(self):
        for folder in ('v12', 'v13'):
            (self.root / 'guide' / folder / 'power-reference.webp').unlink()
        before = self.snapshot()
        error = StringIO()
        with redirect_stderr(error), self.assertRaises(SystemExit):
            self.run_tool(True)
        self.assertIn('power-reference', error.getvalue())
        self.assertEqual(self.snapshot(), before)

    def test_image_destination(self):
        # 撮影を始める前に、公開済みの場所への書き込みを拒否する。
        for args in (['--apply', 'v12'], ['--apply', 'v13'], ['--out', str(ROOT / 'guide' / 'v12')]):
            with self.subTest(args=args):
                result = subprocess.run([sys.executable, str(ROOT / 'tests/score_images.py'),
                                         '--out', str(self.root / 'shots'), '--only', 'no-such-job', *args],
                                        capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('上書き', result.stderr)

    def test_staging_failure(self):
        before = self.snapshot()
        # 2つ目の別名ファイルで内容の検証に失敗したら、まだ1つも置き換えていない。
        original = Path.read_bytes
        def corrupt(path):
            data = original(path)
            return b'broken' if path.name.startswith('.guide.html.') else data
        with patch.object(Path, 'read_bytes', corrupt), patch('os.replace') as replace:
            with self.assertRaisesRegex(OSError, 'guide.html'):
                self.run_tool(False)
            replace.assert_not_called()
        self.assertEqual(self.snapshot(), before)


if __name__ == '__main__':
    unittest.main()
