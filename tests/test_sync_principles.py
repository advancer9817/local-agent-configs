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


def make_repo(base: Path) -> Path:
    repo = base / 'repo'
    (repo / 'core/env').mkdir(parents=True)
    (repo / 'core/AGENTS.md').write_text('# 约束\n- 规则一\n', encoding='utf-8')
    (repo / 'core/env/t.md').write_text('## 环境 t\n', encoding='utf-8')
    for rel in ('claude/CLAUDE.md', 'codex/AGENTS.md', 'hermes/SOUL.md'):
        path = repo / rel
        path.parent.mkdir(parents=True)
        path.write_text(HINDSIGHT + '\n\n' + sp.EMPTY_BLOCK + '\n', encoding='utf-8')
    return repo


class CliTest(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.mkdtemp(prefix='sync-principles-'))
        self.repo = make_repo(base)
        self.home = base / 'home'
        self.home.mkdir()
        self.state = self.home / '.config/personal-principles'
        self.targets = sp.targets(self.home)

    def run_main(self, *args):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = sp.main(['--home', str(self.home), *args], repo=self.repo)
        return code, out.getvalue()

    def expected_block(self):
        return sp.render_block((self.repo / 'core/AGENTS.md').read_text(encoding='utf-8'),
                               (self.repo / 'core/env/t.md').read_text(encoding='utf-8'))

    def backup_dirs(self):
        root = self.state / 'backups'
        return sorted(root.iterdir()) if root.exists() else []

    def test_targets(self):
        self.assertEqual(self.targets, {
            'claude': self.home / '.claude/CLAUDE.md',
            'codex': self.home / '.codex/AGENTS.md',
            'hermes': self.home / '.hermes/SOUL.md'})

    def test_dry_run_writes_nothing(self):
        path = self.targets['claude']
        path.parent.mkdir(parents=True)
        path.write_text(HINDSIGHT + '\n', encoding='utf-8')
        before = path.stat().st_mtime_ns
        code, out = self.run_main('--env', 't')
        self.assertEqual(code, 0)
        self.assertEqual(path.read_text(encoding='utf-8'), HINDSIGHT + '\n')
        self.assertEqual(path.stat().st_mtime_ns, before)
        self.assertFalse(self.targets['codex'].exists())
        self.assertIn('---', out)
        self.assertIn('+++', out)
        self.assertFalse(self.state.exists())

    def test_apply_creates_and_records(self):
        import json
        code, _ = self.run_main('--env', 't', '--apply')
        self.assertEqual(code, 0)
        for path in self.targets.values():
            self.assertEqual(path.read_text(encoding='utf-8'), self.expected_block() + '\n\n')
        state = json.loads((self.state / 'state.json').read_text())
        self.assertEqual(set(state['targets']), {'claude', 'codex', 'hermes'})
        self.assertEqual((self.state / 'env').read_text().strip(), 't')

    def test_apply_is_idempotent(self):
        self.targets['claude'].parent.mkdir(parents=True)
        self.targets['claude'].write_text(HINDSIGHT + '\n', encoding='utf-8')
        self.run_main('--env', 't', '--apply')
        backups = self.backup_dirs()
        mtimes = {n: p.stat().st_mtime_ns for n, p in self.targets.items()}
        code, _ = self.run_main('--apply')
        self.assertEqual(code, 0)
        self.assertEqual(self.backup_dirs(), backups)
        self.assertEqual({n: p.stat().st_mtime_ns for n, p in self.targets.items()}, mtimes)

    def test_backup_before_write(self):
        path = self.targets['claude']
        path.parent.mkdir(parents=True)
        path.write_text(HINDSIGHT + '\n# 原内容\n', encoding='utf-8')
        self.run_main('--env', 't', '--apply')
        (stamp,) = self.backup_dirs()
        self.assertEqual((stamp / 'claude/CLAUDE.md').read_text(encoding='utf-8'),
                         HINDSIGHT + '\n# 原内容\n')

    def test_refuses_hand_edit(self):
        self.run_main('--env', 't', '--apply')
        path = self.targets['codex']
        edited = path.read_text(encoding='utf-8').replace('- 规则一', '- 手改')
        path.write_text(edited, encoding='utf-8')
        (self.repo / 'core/AGENTS.md').write_text('# 约束\n- 规则二\n', encoding='utf-8')
        code, out = self.run_main('--apply')
        self.assertEqual(code, 1)
        self.assertEqual(path.read_text(encoding='utf-8'), edited)
        self.assertIn('codex', out)
        self.assertIn('规则二', self.targets['claude'].read_text(encoding='utf-8'))
        code, _ = self.run_main('--apply', '--force')
        self.assertEqual(code, 0)
        self.assertIn('规则二', path.read_text(encoding='utf-8'))

    def test_existing_empty_block_is_not_drift(self):
        self.run_main('--env', 't', '--apply')
        for path in self.targets.values():
            path.write_text(HINDSIGHT + '\n\n' + sp.EMPTY_BLOCK + '\n', encoding='utf-8')
        code, _ = self.run_main('--apply')
        self.assertEqual(code, 0)
        self.assertIn('规则一', self.targets['hermes'].read_text(encoding='utf-8'))

    def test_unrecorded_full_block_is_drift(self):
        path = self.targets['hermes']
        path.parent.mkdir(parents=True)
        path.write_text(sp.render_block('别处写的', None) + '\n', encoding='utf-8')
        code, out = self.run_main('--env', 't', '--apply')
        self.assertEqual(code, 1)
        self.assertIn('别处写的', path.read_text(encoding='utf-8'))
        self.assertIn('hermes', out)

    def test_corrupt_marker_skips_target(self):
        path = self.targets['codex']
        path.parent.mkdir(parents=True)
        path.write_text(sp.BEGIN + '\n半截\n', encoding='utf-8')
        code, out = self.run_main('--env', 't', '--apply')
        self.assertEqual(code, 1)
        self.assertEqual(path.read_text(encoding='utf-8'), sp.BEGIN + '\n半截\n')
        self.assertIn('codex', out)
        self.assertIn('规则一', self.targets['claude'].read_text(encoding='utf-8'))
        self.assertIn('规则一', self.targets['hermes'].read_text(encoding='utf-8'))

    def test_check(self):
        self.run_main('--env', 't', '--apply')
        snapshot = {n: p.read_text(encoding='utf-8') for n, p in self.targets.items()}
        self.assertEqual(self.run_main('--check')[0], 0)
        (self.repo / 'core/AGENTS.md').write_text('# 约束\n- 变了\n', encoding='utf-8')
        self.assertEqual(self.run_main('--check')[0], 1)
        self.assertEqual({n: p.read_text(encoding='utf-8') for n, p in self.targets.items()},
                         snapshot)
        (self.repo / 'core/AGENTS.md').write_text('# 约束\n- 规则一\n', encoding='utf-8')
        self.assertEqual(self.run_main('--check')[0], 0)
        (self.repo / 'codex/AGENTS.md').write_text(self.expected_block() + '\n', encoding='utf-8')
        self.assertEqual(self.run_main('--check')[0], 1)

    def test_hindsight_failure_keeps_written_files(self):
        from unittest import mock
        import principles_hindsight
        with mock.patch.object(principles_hindsight, 'sync_hindsight', return_value=2) as sync:
            code, _ = self.run_main('--env', 't', '--apply', '--hindsight')
        self.assertEqual(code, 2)
        core, state_dir, conn = sync.call_args.args
        self.assertEqual(core, (self.repo / 'core/AGENTS.md').read_text(encoding='utf-8'))
        self.assertEqual(state_dir, self.state)
        self.assertEqual(conn, self.home / '.config/hindsight/connection.json')
        self.assertIn('规则一', self.targets['claude'].read_text(encoding='utf-8'))

    def test_only_limits_targets(self):
        code, _ = self.run_main('--env', 't', '--apply', '--only', 'codex')
        self.assertEqual(code, 0)
        self.assertTrue(self.targets['codex'].exists())
        self.assertFalse(self.targets['claude'].exists())
        self.assertFalse(self.targets['hermes'].exists())

    def test_apply_keeps_crlf_outside_block(self):
        path = self.targets['hermes']
        path.parent.mkdir(parents=True)
        original = (HINDSIGHT + '\n\n# 人设\n').replace('\n', '\r\n')
        path.write_bytes(original.encode('utf-8'))
        self.run_main('--env', 't', '--apply', '--only', 'hermes')
        data = path.read_bytes().decode('utf-8')
        self.assertEqual(data.count('\r\n'), original.count('\r\n'))
        self.assertTrue(data.endswith('\r\n# 人设\r\n'))
        self.assertEqual(self.run_main('--apply', '--only', 'hermes')[0], 0)

    def test_preserves_mode(self):
        path = self.targets['claude']
        path.parent.mkdir(parents=True)
        path.write_text(HINDSIGHT + '\n', encoding='utf-8')
        path.chmod(0o600)
        self.run_main('--env', 't', '--apply')
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)


if __name__ == '__main__':
    unittest.main(verbosity=2)
