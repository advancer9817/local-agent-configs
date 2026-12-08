#!/usr/bin/env python3
"""把 core/AGENTS.md 以固定文档 personal-principles 整篇替换写入 Hindsight。

自带极简 MCP 客户端（协议写法参照 apps/hindsight-session-ingest/hindsight-hook.py），
不导入仓库 hook。token 只从 connection.json 读取，不打印、不写日志。
"""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import urllib.request

from sync_principles import CST, load_state, save_state

DOCUMENT_ID = 'personal-principles'
TAGS = ['personal-principles', 'source:local-agent-configs']
CONTEXT = '个人工程约束（单一源头副本）'
SOURCE = 'local-agent-configs/core/AGENTS.md'
LOG_NAME = 'hindsight-sync.log'


def _post(url: str, payload: dict, headers: dict, timeout: int) -> dict:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers)
    with opener.open(req, timeout=timeout) as resp:
        session = resp.headers.get('Mcp-Session-Id')
        if session:
            headers['Mcp-Session-Id'] = session
        body = resp.read().decode()
    if not body:
        return {}
    if body.lstrip().startswith('{'):
        return json.loads(body)
    events = [json.loads(line[5:].strip()) for line in body.splitlines() if line.startswith('data:')]
    return events[-1] if events else {}


def mcp_call(tool: str, args: dict, conn_path: Path, timeout: int = 35) -> dict:
    cfg = json.loads(Path(conn_path).read_text(encoding='utf-8'))
    url = cfg['mcp_url']
    headers = {'Content-Type': 'application/json',
               'Accept': 'application/json, text/event-stream',
               'Authorization': 'Bearer ' + cfg['mcp_token']}
    init = _post(url, {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                       'params': {'protocolVersion': '2024-11-05', 'capabilities': {},
                                  'clientInfo': {'name': 'sync-principles', 'version': '1'}}},
                 headers, 8)
    if init.get('error') or 'result' not in init:
        raise RuntimeError('MCP 初始化失败')
    _post(url, {'jsonrpc': '2.0', 'method': 'notifications/initialized'}, headers, 8)
    result = _post(url, {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
                         'params': {'name': tool, 'arguments': args}}, headers, timeout)
    if result.get('error'):
        raise RuntimeError(f'MCP 调用 {tool} 失败')
    content = result.get('result', {}).get('content', [])
    text = '\n'.join(x.get('text', '') for x in content if x.get('type') == 'text')
    if result.get('result', {}).get('isError'):
        # 工具层失败；not found 时服务端 isError=False（2026-12-08 实测），不受影响
        raise RuntimeError(f'MCP 工具 {tool} 报错：{text[:200]}')
    try:
        value = json.loads(text)
    except ValueError:
        return {'text': text}
    return value if isinstance(value, dict) else {'value': value}


def _server_sha(document: dict) -> str | None:
    """get_document 把 retain 时的 metadata 放在 document_metadata 下（2026-12-08 实测）。"""
    metadata = document.get('document_metadata')
    return metadata.get('sha256') or None if isinstance(metadata, dict) else None


def _token(conn_path: Path) -> str | None:
    try:
        return json.loads(Path(conn_path).read_text(encoding='utf-8')).get('mcp_token') or None
    except (OSError, ValueError):
        return None


def _log_failure(state_dir: Path, conn_path: Path, error: Exception) -> Path:
    message = str(error)
    token = _token(conn_path)
    if token:
        message = message.replace(token, '[REDACTED]')
    log = state_dir / LOG_NAME
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open('a', encoding='utf-8') as handle:
        handle.write(f'{datetime.now(CST).isoformat(timespec="seconds")} '
                     f'{type(error).__name__}: {message}\n')
    return log


def _needs_upload(sha: str, state: dict, conn_path: Path, call) -> bool:
    # 连接或协议失败直接抛出，由调用方记录并返回非 0；只有服务端答复但缺 sha 时才看本地记录
    document = call('get_document', {'document_id': DOCUMENT_ID}, conn_path)
    error = str(document.get('error') or '')
    if 'not found' in error.lower():
        return True
    server = _server_sha(document)
    if server is not None:
        return server != sha
    return state.get('hindsight') != sha


def sync_hindsight(core: str, state_dir: Path, conn_path: Path, call=mcp_call) -> int:
    sha = hashlib.sha256(core.encode('utf-8')).hexdigest()
    state = load_state(state_dir)
    try:
        if not _needs_upload(sha, state, conn_path, call):
            print('Hindsight 已是最新')
            return 0
        result = call('retain', {'content': core, 'context': CONTEXT,
                                 'document_id': DOCUMENT_ID, 'update_mode': 'replace',
                                 'tags': TAGS,
                                 'metadata': {'source': SOURCE, 'sha256': sha,
                                              'client': 'sync_principles'}}, conn_path)
        if result.get('error'):
            raise RuntimeError(f'retain 返回错误：{result["error"]}')
    except Exception as error:  # 任何失败都记录后返回非 0，不声称成功
        log = _log_failure(state_dir, conn_path, error)
        print(f'Hindsight 同步失败，详见 {log}')
        return 2
    save_state(state_dir, {**state, 'hindsight': sha})
    print(f'Hindsight 已更新（sha256 {sha[:12]}）')
    return 0
