#!/usr/bin/env python3
"""把 core/AGENTS.md + core/env/<环境>.md 分发到各工具全局指令文件的标记块中。"""
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BEGIN = '<!-- personal-principles-begin -->'
END = '<!-- personal-principles-end -->'
NOTE = '<!-- 由 local-agent-configs/core 生成；改源头后运行 scripts/sync_principles.py，不要在这里手改 -->'
HINDSIGHT_END = '<!-- hindsight-memory-rules-end -->'
EMPTY_BLOCK = BEGIN + '\n' + END


def render_block(core: str, env: str | None) -> str:
    parts = [BEGIN, NOTE, core.strip()]
    if env is not None:
        parts += ['', env.strip()]
    return '\n'.join(parts) + '\n' + END


def find_block(text: str) -> tuple[int, int] | None:
    """返回唯一标记块的 [start, end) 区间；标记损坏时抛 ValueError。"""
    begins, ends = text.count(BEGIN), text.count(END)
    if begins == 0 and ends == 0:
        return None
    if begins != 1 or ends != 1:
        raise ValueError(f'约束标记不成对：begin={begins} end={ends}')
    start, end_at = text.index(BEGIN), text.index(END)
    if end_at < start:
        raise ValueError('约束标记顺序颠倒')
    return start, end_at + len(END)


def block_of(text: str) -> str | None:
    span = find_block(text)
    return None if span is None else text[span[0]:span[1]]


def put_block(text: str, block: str) -> str:
    span = find_block(text)
    if span is not None:
        return text[:span[0]] + block + text[span[1]:]
    anchor = text.find(HINDSIGHT_END)
    if anchor >= 0:
        cut = anchor + len(HINDSIGHT_END)
        return text[:cut] + '\n\n' + block + text[cut:]
    return block + '\n\n' + text


def resolve_env(cli: str | None, state_dir: Path, env_dir: Path) -> str:
    choices = sorted(p.stem for p in env_dir.glob('*.md'))
    name = cli
    if name is None and (state_dir / 'env').is_file():
        name = (state_dir / 'env').read_text(encoding='utf-8').strip() or None
    if name is None or name not in choices:
        shown = name if name is not None else '（未指定）'
        raise SystemExit(f'未知环境 {shown}；可选：{", ".join(choices)}。用 --env 指定。')
    return name
