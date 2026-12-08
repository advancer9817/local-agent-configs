#!/usr/bin/env python3
"""sync_principles：标记块渲染、替换、环境解析与分发命令行。"""
from pathlib import Path
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'scripts'))

import sync_principles as sp  # noqa: E402

HINDSIGHT = '<!-- hindsight-memory-rules-begin -->\nH\n' + sp.HINDSIGHT_END


class BlockTest(unittest.TestCase):
    def test_render_with_env(self):
        self.assertEqual(sp.render_block('A\n', 'B\n'),
                         sp.BEGIN + '\n' + sp.NOTE + '\nA\n\nB\n' + sp.END)

    def test_render_without_env(self):
        self.assertEqual(sp.render_block('A', None),
                         sp.BEGIN + '\n' + sp.NOTE + '\nA\n' + sp.END)

    def test_put_after_hindsight(self):
        block = sp.render_block('A', None)
        text = HINDSIGHT + '\n\n# 旧\n'
        self.assertEqual(sp.put_block(text, block),
                         HINDSIGHT + '\n\n' + block + '\n\n# 旧\n')

    def test_put_at_top_when_no_hindsight(self):
        block = sp.render_block('A', None)
        self.assertEqual(sp.put_block('X\n', block), block + '\n\nX\n')

    def test_put_replaces_existing(self):
        old = sp.render_block('OLD', None)
        new = sp.render_block('NEW', None)
        text = HINDSIGHT + '\n\n' + old + '\n\n# 人设\n'
        result = sp.put_block(text, new)
        self.assertEqual(result, HINDSIGHT + '\n\n' + new + '\n\n# 人设\n')
        start, end = sp.find_block(result)
        self.assertEqual(result[start:end], new)
        self.assertEqual(sp.block_of(result), new)

    def test_preserves_crlf_and_no_trailing_newline(self):
        old = sp.render_block('OLD', None)
        new = sp.render_block('NEW', None)
        result = sp.put_block('a\r\n' + old + '\r\nb', new)
        self.assertEqual(result, 'a\r\n' + new + '\r\nb')

    def test_unpaired_marker_raises(self):
        for text in (sp.BEGIN + '\nx\n', 'x\n' + sp.END,
                     sp.END + '\n' + sp.BEGIN,
                     sp.EMPTY_BLOCK + '\n' + sp.EMPTY_BLOCK):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    sp.find_block(text)
                with self.assertRaises(ValueError):
                    sp.put_block(text, sp.EMPTY_BLOCK)

    def test_no_block(self):
        self.assertIsNone(sp.find_block('plain'))
        self.assertIsNone(sp.block_of('plain'))

    def test_resolve_env(self):
        base = Path(tempfile.mkdtemp())
        env_dir, state_dir = base / 'env', base / 'state'
        env_dir.mkdir()
        state_dir.mkdir()
        (env_dir / 'wsl.md').write_text('w')
        (env_dir / 'gcp.md').write_text('g')
        (state_dir / 'env').write_text(' gcp \n')
        self.assertEqual(sp.resolve_env('wsl', state_dir, env_dir), 'wsl')
        self.assertEqual(sp.resolve_env(None, state_dir, env_dir), 'gcp')
        with self.assertRaises(SystemExit) as caught:
            sp.resolve_env('nope', state_dir, env_dir)
        self.assertIn('gcp, wsl', str(caught.exception))
        (state_dir / 'env').unlink()
        with self.assertRaises(SystemExit) as caught:
            sp.resolve_env(None, state_dir, env_dir)
        self.assertIn('wsl', str(caught.exception))


if __name__ == '__main__':
    unittest.main(verbosity=2)
