#!/usr/bin/env python3
"""principles_hindsight：固定文档同步、哈希跳过与失败记录（不联网）。"""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'scripts'))

import principles_hindsight as ph  # noqa: E402

CORE = '# 约束\n- 规则一\n'
SHA = hashlib.sha256(CORE.encode('utf-8')).hexdigest()
TOKEN = 'tok-SECRET-123'


class Recorder:
    def __init__(self, document=None, fail=None):
        self.document = document
        self.fail = fail
        self.calls = []

    def __call__(self, tool, args, conn_path):
        self.calls.append((tool, args))
        if self.fail:
            raise self.fail
        if tool == 'get_document':
            return self.document
        return {'success': True}


class HindsightSyncTest(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.mkdtemp(prefix='principles-hindsight-'))
        self.state_dir = base / 'state'
        self.conn = base / 'connection.json'
        self.conn.write_text(json.dumps({'mcp_url': 'http://127.0.0.1:9/mcp/x/',
                                         'mcp_token': TOKEN}))

    def run_sync(self, call, conn=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ph.sync_hindsight(CORE, self.state_dir, conn or self.conn, call=call)
        return code, out.getvalue() + err.getvalue()

    def log_lines(self):
        path = self.state_dir / 'hindsight-sync.log'
        return path.read_text(encoding='utf-8').splitlines() if path.exists() else []

    # 2026-12-08 实测 get_document 返回结构：sha 在 document_metadata 下
    def test_skip_when_server_hash_matches(self):
        call = Recorder({'id': 'personal-principles', 'document_metadata': {'sha256': SHA}})
        code, _ = self.run_sync(call)
        self.assertEqual(code, 0)
        self.assertEqual([tool for tool, _ in call.calls], ['get_document'])

    def test_server_hash_wins_over_local_state(self):
        self.state_dir.mkdir(parents=True)
        (self.state_dir / 'state.json').write_text(json.dumps({'targets': {}, 'hindsight': SHA}))
        call = Recorder({'id': 'personal-principles', 'document_metadata': {'sha256': 'old'}})
        self.assertEqual(self.run_sync(call)[0], 0)
        self.assertIn('retain', [tool for tool, _ in call.calls])

    def test_upload_when_not_found(self):
        call = Recorder({'error': "Document 'personal-principles' not found"})
        code, _ = self.run_sync(call)
        self.assertEqual(code, 0)
        retains = [args for tool, args in call.calls if tool == 'retain']
        self.assertEqual(len(retains), 1)
        args = retains[0]
        self.assertEqual(args['content'], CORE)
        self.assertEqual(args['document_id'], 'personal-principles')
        self.assertEqual(args['update_mode'], 'replace')
        self.assertEqual(args['tags'], ['personal-principles', 'source:local-agent-configs'])
        self.assertEqual(args['metadata'], {'source': 'local-agent-configs/core/AGENTS.md',
                                            'sha256': SHA, 'client': 'sync_principles'})
        self.assertEqual(args['context'], '个人工程约束（单一源头副本）')
        state = json.loads((self.state_dir / 'state.json').read_text())
        self.assertEqual(state['hindsight'], SHA)

    def test_falls_back_to_local_state_without_server_hash(self):
        self.state_dir.mkdir(parents=True)
        (self.state_dir / 'state.json').write_text(json.dumps({'targets': {}, 'hindsight': SHA}))
        call = Recorder({'document_id': 'personal-principles'})
        self.assertEqual(self.run_sync(call)[0], 0)
        self.assertNotIn('retain', [tool for tool, _ in call.calls])

    def test_failure_logged_without_token(self):
        call = Recorder(fail=RuntimeError('bad ' + TOKEN))
        code, output = self.run_sync(call)
        self.assertEqual(code, 2)
        lines = self.log_lines()
        self.assertEqual(len(lines), 1)
        self.assertIn('[REDACTED]', lines[0])
        self.assertNotIn(TOKEN, lines[0])
        self.assertNotIn(TOKEN, output)
        self.assertFalse((self.state_dir / 'state.json').exists())

    def test_retain_error_payload_is_failure(self):
        class RetainFails(Recorder):
            def __call__(self, tool, args, conn_path):
                super().__call__(tool, args, conn_path)
                if tool == 'retain':
                    return {'error': 'quota exceeded'}
                return {'error': 'not found'}
        code, _ = self.run_sync(RetainFails())
        self.assertEqual(code, 2)
        self.assertEqual(len(self.log_lines()), 1)

    def test_missing_connection_file(self):
        code, output = self.run_sync(ph.mcp_call, conn=self.conn.parent / 'absent.json')
        self.assertEqual(code, 2)
        self.assertEqual(len(self.log_lines()), 1)
        self.assertIn('hindsight-sync.log', output)

    def test_unreachable_is_failure_even_when_state_matches(self):
        self.state_dir.mkdir(parents=True)
        (self.state_dir / 'state.json').write_text(json.dumps({'targets': {}, 'hindsight': SHA}))
        code, output = self.run_sync(Recorder(fail=OSError('connection refused')))
        self.assertEqual(code, 2)
        self.assertEqual(len(self.log_lines()), 1)
        self.assertNotIn('已是最新', output)


class McpCallTest(unittest.TestCase):
    def call_with(self, final):
        from unittest import mock
        conn = Path(tempfile.mkdtemp()) / 'connection.json'
        conn.write_text(json.dumps({'mcp_url': 'http://127.0.0.1:9/', 'mcp_token': TOKEN}))
        replies = iter([{'result': {}}, {}, final])
        with mock.patch.object(ph, '_post', side_effect=lambda *a: next(replies)):
            return ph.mcp_call('retain', {}, conn)

    def test_tool_is_error_raises(self):
        final = {'result': {'isError': True,
                            'content': [{'type': 'text', 'text': 'Error executing tool retain: bad'}]}}
        with self.assertRaises(RuntimeError):
            self.call_with(final)

    def test_not_found_payload_is_returned(self):
        # 2026-12-08 实测：not found 时 isError=False，错误放在 JSON 文本里
        text = json.dumps({'error': "Document 'x' not found"})
        final = {'result': {'isError': False, 'content': [{'type': 'text', 'text': text}]}}
        self.assertEqual(self.call_with(final), {'error': "Document 'x' not found"})


if __name__ == '__main__':
    unittest.main(verbosity=2)
