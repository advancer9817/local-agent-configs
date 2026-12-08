#!/usr/bin/env python3
"""把 core/AGENTS.md + core/env/<环境>.md 分发到各工具全局指令文件的标记块中。"""
import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile

CST = timezone(timedelta(hours=8), 'CST')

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


def targets(home: Path) -> dict[str, Path]:
    return {'claude': home / '.claude/CLAUDE.md',
            'codex': home / '.codex/AGENTS.md',
            'hermes': home / '.hermes/SOUL.md'}


def mirrors(repo: Path) -> list[Path]:
    return [repo / 'claude/CLAUDE.md', repo / 'codex/AGENTS.md', repo / 'hermes/SOUL.md']


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def load_state(state_dir: Path) -> dict:
    path = state_dir / 'state.json'
    state = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    state.setdefault('targets', {})
    return state


def save_state(state_dir: Path, state: dict) -> None:
    state_dir.mkdir(parents=True, exist_ok=True)
    atomic_write(state_dir / 'state.json', json.dumps(state, ensure_ascii=False, indent=2) + '\n')


def read_raw(path: Path) -> str:
    """按原样读取（不把 CRLF 转成 LF），保证块外内容写回后逐字节不变。"""
    if not path.exists():
        return ''
    with path.open(encoding='utf-8', newline='') as handle:
        return handle.read()


def atomic_write(path: Path, text: str) -> None:
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', newline='', dir=path.parent,
                                     prefix='.' + path.name + '.', delete=False) as handle:
        handle.write(text)
    os.replace(handle.name, path)
    os.chmod(path, mode)


@dataclass(frozen=True)
class Change:
    name: str
    path: Path
    old: str
    new: str
    problem: str | None = None


def plan_change(name: str, path: Path, block: str, recorded: str | None, force: bool) -> Change:
    old = read_raw(path)
    try:
        current = block_of(old)
        new = put_block(old, block)
    except ValueError as error:
        return Change(name, path, old, old, f'标记损坏，已跳过：{error}')
    hand_edited = (current not in (None, EMPTY_BLOCK, block)
                   and (recorded is None or sha256(current) != recorded))
    if hand_edited and not force:
        return Change(name, path, old, old, '约束块被手改过，拒绝覆盖（确认后加 --force）')
    return Change(name, path, old, new)


def show_diff(change: Change) -> None:
    diff = difflib.unified_diff(change.old.splitlines(keepends=True),
                                change.new.splitlines(keepends=True),
                                fromfile=str(change.path), tofile=str(change.path) + '（同步后）')
    sys.stdout.writelines(diff)


def new_backup_dir(state_dir: Path) -> Path:
    stamp = datetime.now(CST).strftime('%Y%m%d-%H%M%S')
    root = state_dir / 'backups'
    candidate, suffix = root / stamp, 1
    while candidate.exists():
        candidate, suffix = root / f'{stamp}-{suffix}', suffix + 1
    return candidate


def apply_changes(changes: list[Change], state_dir: Path, state: dict, block: str) -> None:
    pending = [c for c in changes if c.problem is None and c.new != c.old]
    backup = new_backup_dir(state_dir) if any(c.path.exists() for c in pending) else None
    for change in pending:
        if change.path.exists():
            saved = backup / change.name / change.path.name
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(change.path, saved)
        atomic_write(change.path, change.new)
        print(f'[{change.name}] 已写入 {change.path}')
    for change in changes:
        if change.problem is None:
            state['targets'][change.name] = sha256(block)
    save_state(state_dir, state)


def check(home: Path, repo: Path, block: str) -> list[str]:
    problems = []
    for name, path in targets(home).items():
        try:
            current = block_of(path.read_text(encoding='utf-8')) if path.exists() else None
        except ValueError as error:
            current, problems = None, problems + [f'[{name}] 标记损坏：{error}']
        if current != block:
            problems.append(f'[{name}] 与源头不一致：{path}')
    for mirror in mirrors(repo):
        try:
            current = block_of(mirror.read_text(encoding='utf-8')) if mirror.exists() else None
        except ValueError:
            current = None
        if current != EMPTY_BLOCK:
            problems.append(f'[镜像] 应为空约束块：{mirror}')
    return problems


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home', type=Path, default=Path.home())
    parser.add_argument('--env', help='环境名，对应 core/env/<名称>.md；首次 --apply 后会记住')
    parser.add_argument('--apply', action='store_true', help='写入（默认只显示差异）')
    parser.add_argument('--check', action='store_true', help='只检查漂移，不写入')
    parser.add_argument('--force', action='store_true', help='覆盖被手改过的约束块')
    parser.add_argument('--hindsight', action='store_true', help='同步 core/AGENTS.md 到 Hindsight')
    parser.add_argument('--only', choices=('claude', 'codex', 'hermes'),
                        help='只处理一个工具（恢复单个工具配置时使用）')
    return parser.parse_args(argv)


def main(argv: list[str] | None = None, repo: Path = REPO) -> int:
    args = parse_args(argv)
    home = args.home.expanduser()
    state_dir = home / '.config/personal-principles'
    env = resolve_env(args.env, state_dir, repo / 'core/env')
    core = (repo / 'core/AGENTS.md').read_text(encoding='utf-8')
    block = render_block(core, (repo / 'core/env' / f'{env}.md').read_text(encoding='utf-8'))
    if args.check:
        problems = check(home, repo, block)
        print('\n'.join(problems) if problems else '一致：目标与源头相同，镜像为空块')
        return 1 if problems else 0
    state = load_state(state_dir)
    changes = [plan_change(name, path, block, state['targets'].get(name), args.force)
               for name, path in targets(home).items() if args.only in (None, name)]
    for change in changes:
        if change.problem:
            print(f'[{change.name}] {change.problem}：{change.path}')
        elif change.new != change.old and not args.apply:
            show_diff(change)
    if args.apply:
        apply_changes(changes, state_dir, state, block)
        if args.env:
            atomic_write(state_dir / 'env', env + '\n')
    code = 1 if any(c.problem for c in changes) else 0
    if args.hindsight:
        import principles_hindsight  # 延迟导入，避免循环依赖
        conn = home / '.config/hindsight/connection.json'
        code = max(code, principles_hindsight.sync_hindsight(core, state_dir, conn))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
