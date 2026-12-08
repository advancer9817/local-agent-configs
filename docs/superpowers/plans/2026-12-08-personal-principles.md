# 个人约束总站与项目文档体系 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal：** 建立 `core/` 作为个人约束唯一源头，用 `scripts/sync_principles.py` 分发到 Claude Code / Codex / Hermes 并同步 Hindsight；落地 7 份项目文档模板；卸载 everything-claude-code；修复 Codex 恢复路径。

**Architecture：** 纯标准库 Python 脚本，以 `<!-- personal-principles-begin/end -->` 标记块写入各工具全局指令文件；本地 state 记录每个目标块的 sha256，用于防止覆盖手改；Hindsight 通过自写的极简 MCP 客户端，以固定 `document_id` 整篇替换。

**Tech Stack：** Python 3.12 标准库，`unittest`。

**Spec：** `docs/superpowers/specs/2026-12-08-personal-principles-and-project-docs-design.md`

## Global Constraints

- 只用 Python 标准库；测试用 `unittest`，测试文件放 `tests/`，通过 `sys.path.insert(0, str(REPO / 'scripts'))` 导入。
- 时间用 CST（`Asia/Shanghai`），日期格式 `YYYY-MM-DD`，备份目录名格式 `%Y%m%d-%H%M%S`。
- 标记：`<!-- personal-principles-begin -->` / `<!-- personal-principles-end -->`；Hindsight 段结束标记为 `<!-- hindsight-memory-rules-end -->`。
- 块内第二行固定为：`<!-- 由 local-agent-configs/core 生成；改源头后运行 scripts/sync_principles.py，不要在这里手改 -->`
- 状态目录：`<home>/.config/personal-principles/`，含 `env`、`state.json`、`backups/`、`hindsight-sync.log`。
- 默认只演示差异；只有 `--apply` 才写文件；写前备份，原子写入，保留原权限。
- Hindsight：`document_id=personal-principles`，`update_mode=replace`，`tags=["personal-principles","source:local-agent-configs"]`，metadata 为 `{"source":"local-agent-configs/core/AGENTS.md","sha256":<hex>,"client":"sync_principles"}`，只上传 `core/AGENTS.md`。
- token 只从 `~/.config/hindsight/connection.json` 读取，绝不出现在 stdout、stderr 或日志中。
- 不改 `~/.local/lib/hindsight/` 下任何文件，不改 Hindsight 段内容。
- 只做本地提交，不推送。仓库里已有他人未提交的改动（`ITERATION.md`、`README.md`、`docs/hindsight-initializer.md`、`hermes/config.yaml`）不纳入本计划的提交。

## Review Focus

1. 目标文件不存在（如新机器没有 `~/.codex/AGENTS.md`）：`--apply` 新建文件，内容只有约束块，不报错。
2. 只有 begin 没有 end，或出现两组标记：该目标报错并跳过，绝不写入；其他目标照常处理，退出码 1。
3. 块外内容（Hindsight 段、Hermes 人设、CRLF、文件末尾无换行）在写入后逐字节不变。
4. 连续两次 `--apply`：第二次不写文件，也不产生新的备份目录。
5. `connection.json` 缺失或 Hindsight 不可达：退出码非 0，日志追加一行且不含 token；同一次运行中前面已写入的文件不回滚。

---

### Task 1：core 源头内容与模板

**Files:**
- Create: `core/AGENTS.md`（正文照抄 spec 5.2 的代码块，含第 2 节"先查技能"一条）
- Create: `core/env/wsl.md`（正文照抄 spec 5.3 的代码块）
- Create: `core/README.md`（说明：源头与环境文件的关系、如何改、如何运行同步、为什么不在目标文件里手改）
- Create: `core/templates/AGENTS.md`、`core/templates/docs/OVERVIEW.md`、`docs/ARCHITECTURE.md`、`docs/STATUS.md`、`docs/TODO.md`、`docs/ITERATION.md`、`docs/decisions/0000-template.md`（均在 `core/templates/` 下，正文照抄 spec 5.4）
- Test: `tests/test_core_content.py`

**Interfaces:**
- Produces: `REPO/core/AGENTS.md`、`REPO/core/env/<name>.md`，供 Task 2 读取。

- [ ] **Step 1：写失败测试** `tests/test_core_content.py`
  - `test_core_has_sections`：`core/AGENTS.md` 依次包含 `## 1. 基本原则`、`## 2. 沟通与开工`、`## 3. 安全红线`、`## 4. 交付物`、`## 5. 项目文档`、`## 6. 长期记忆`。
  - `test_core_is_machine_neutral`：`core/AGENTS.md` 不匹配 `r'/home/[^/\s]+|/mnt/[a-z]/Users/|(?i:[a-z]:[\\/]+Users[\\/]+)'`。
  - `test_core_has_no_markers`：`core/AGENTS.md` 和 `core/env/*.md` 都不包含 `personal-principles-begin` 和 `hindsight-memory-rules`。
  - `test_templates_complete`：`core/templates/` 下的文件集合恰为 `{'AGENTS.md','docs/OVERVIEW.md','docs/ARCHITECTURE.md','docs/STATUS.md','docs/TODO.md','docs/ITERATION.md','docs/decisions/0000-template.md'}`。
  - `test_status_template_has_date`：`docs/STATUS.md` 模板含 `最后更新：YYYY-MM-DD`。
- [ ] **Step 2：** `python3 -m unittest tests.test_core_content -v`，预期 FAIL（文件不存在）。
- [ ] **Step 3：** 按 spec 创建上述文件。
- [ ] **Step 4：** 同上命令，预期 5 项全部 PASS。
- [ ] **Step 5：** 提交 `git add core tests/test_core_content.py docs/superpowers/specs/2026-12-08-personal-principles-and-project-docs-design.md docs/superpowers/plans/2026-12-08-personal-principles.md`（设计文档与计划随首个提交入库），提交信息为 `feat(core): 个人约束源头、本机环境文件与项目文档模板`。

### Task 2：标记块渲染与替换（纯函数）

**Files:**
- Create: `scripts/sync_principles.py`（本任务只写纯函数部分）
- Test: `tests/test_sync_principles.py`

**Interfaces:**
- Produces（均在 `sync_principles` 模块）：
  - `BEGIN: str`、`END: str`、`NOTE: str`、`HINDSIGHT_END: str`、`EMPTY_BLOCK: str = BEGIN + '\n' + END`
  - `render_block(core: str, env: str | None) -> str`：返回 `BEGIN\nNOTE\n<core.strip()>\n\n<env.strip()>\nEND`；`env` 为 None 时省略环境部分和其前面的空行。
  - `find_block(text: str) -> tuple[int, int] | None`：返回块的 `[start, end)` 字符区间，end 位于 END 标记末尾；没有块时返回 None；标记不成对、顺序颠倒或出现多组时抛 `ValueError`。
  - `block_of(text: str) -> str | None`：返回块文本或 None（标记损坏时同样抛 `ValueError`）。
  - `put_block(text: str, block: str) -> str`：有块就原位替换；没有块但有 `HINDSIGHT_END` 时，插入到该行之后，并与其隔一个空行；两者都没有就放到文件开头，后接一个空行。块外字符原样保留。
  - `resolve_env(cli: str | None, state_dir: Path, env_dir: Path) -> str`：优先用 `cli`，其次读 `state_dir/'env'`（去掉首尾空白）。名字必须对应 `env_dir/<name>.md`，否则抛 `SystemExit`，消息列出可选项（按文件名排序）。

- [ ] **Step 1：写失败测试**（`class BlockTest`）
  - `test_render_with_env`：`render_block('A\n','B\n') == BEGIN+'\n'+NOTE+'\nA\n\nB\n'+END`
  - `test_render_without_env`：`render_block('A',None) == BEGIN+'\n'+NOTE+'\nA\n'+END`
  - `test_put_after_hindsight`：输入 `'<!-- hindsight-memory-rules-begin -->\nH\n'+HINDSIGHT_END+'\n\n# 旧\n'`，输出等于 `…HINDSIGHT_END+'\n\n'+block+'\n\n# 旧\n'`（Hindsight 段和 `# 旧` 原样保留）
  - `test_put_at_top_when_no_hindsight`：`put_block('X\n', b) == b+'\n\nX\n'`
  - `test_put_replaces_existing`：已含旧块时，替换后块外字节不变，且 `find_block` 只找到一个块
  - `test_preserves_crlf_and_no_trailing_newline`：块外为 `'a\r\nb'` 时保持原样
  - `test_unpaired_marker_raises`：只有 BEGIN、只有 END、出现两组 BEGIN…END，均抛 `ValueError`
  - `test_resolve_env`：cli 优先；没有 cli 时读 env 文件；名字未知时抛 `SystemExit`，消息包含 `wsl`
- [ ] **Step 2：** `python3 -m unittest tests.test_sync_principles -v`，预期 FAIL（ImportError）。
- [ ] **Step 3：** 实现上述函数。
- [ ] **Step 4：** 同上命令，预期全部 PASS。
- [ ] **Step 5：** 提交，信息为 `feat(sync): 约束标记块渲染与替换`。

### Task 3：分发命令行（dry-run / apply / check / force）

**Files:**
- Modify: `scripts/sync_principles.py`
- Test: `tests/test_sync_principles.py`（新增 `class CliTest`，使用临时 HOME）

**Interfaces:**
- Consumes：Task 2 的全部函数。
- Produces：
  - `targets(home: Path) -> dict[str, Path]`，返回 `{'claude': home/'.claude/CLAUDE.md', 'codex': home/'.codex/AGENTS.md', 'hermes': home/'.hermes/SOUL.md'}`
  - `mirrors(repo: Path) -> list[Path]`，即 `[repo/'claude/CLAUDE.md', repo/'codex/AGENTS.md', repo/'hermes/SOUL.md']`
  - `main(argv: list[str] | None = None, repo: Path = REPO) -> int`，参数为 `--home`（默认 `Path.home()`）、`--env`、`--apply`、`--check`、`--force`、`--hindsight`。
  - 退出码：0 表示成功或无差异；1 表示有被拒绝的目标、检查不通过或标记损坏。
  - `state.json` 结构：`{"targets": {"<name>": "<块的 sha256>"}, "hindsight": "<sha256>"}`；首次 `--apply` 成功后写入 `env` 文件。

- [ ] **Step 1：写失败测试**（每个用例都用 `tempfile.mkdtemp()` 作为 home，用临时 repo 目录放 `core/AGENTS.md`、`core/env/t.md` 和三个镜像文件，都通过参数传给 `main`）
  - `test_dry_run_writes_nothing`：运行 `main(['--home',h,'--env','t'], repo=r)`，返回 0；三个目标的 mtime 和内容都不变；stdout 含 `---`/`+++` 形式的差异。
  - `test_apply_creates_and_records`：目标都不存在时运行 `--apply`，三个文件都被创建，内容为渲染出的块；`state.json` 含 3 个 sha256；`env` 文件内容为 `t`。
  - `test_apply_is_idempotent`：连续两次 `--apply`，第二次后 `backups/` 子目录数量不变，文件 mtime 不变。
  - `test_backup_before_write`：已有目标文件时 `--apply`，`backups/<stamp>/claude/CLAUDE.md` 等于原内容。
  - `test_refuses_hand_edit`：`--apply` 后手改目标块内一行，再次 `--apply`，返回 1，该文件不变，stdout 含该目标名；加 `--force` 后返回 0 并覆盖。
  - `test_corrupt_marker_skips_target`：codex 目标只有 BEGIN 时，返回 1；codex 文件不变，claude、hermes 照常写入。
  - `test_check`：同步后 `--check` 返回 0；改动 `core/AGENTS.md` 后 `--check` 返回 1；镜像块非空时返回 1；`--check` 期间不写任何文件。
  - `test_preserves_mode`：目标文件权限为 0o600 时，写入后仍为 0o600。
- [ ] **Step 2：** 运行 `python3 -m unittest tests.test_sync_principles -v`，新增用例预期 FAIL。
- [ ] **Step 3：** 实现 `targets`、`mirrors`、`main`、计划生成、应用、检查逻辑。
  - 原子写入：在同目录 `tempfile.NamedTemporaryFile(delete=False)` 写入，再用 `os.replace`，之后 `os.chmod` 恢复原权限。
  - 差异输出：用 `difflib.unified_diff`。
  - 镜像检查：`block_of(mirror) == EMPTY_BLOCK`。
- [ ] **Step 4：** 同上命令，预期全部 PASS。
- [ ] **Step 5：** 提交，信息为 `feat(sync): 分发、防手改覆盖与漂移检查`。

### Task 4：Hindsight 同步

**Files:**
- Create: `scripts/principles_hindsight.py`
- Modify: `scripts/sync_principles.py`（`--hindsight` 时调用）
- Test: `tests/test_principles_hindsight.py`

**Interfaces:**
- Produces：
  - `mcp_call(tool: str, args: dict, conn_path: Path, timeout: int = 35) -> dict`
    - 参照 `apps/hindsight-session-ingest/hindsight-hook.py` 的 `request`/`mcp_call` 写法：`ProxyHandler({})`，`initialize` → `notifications/initialized` → `tools/call`，带 `Mcp-Session-Id`，同时解析 JSON 和 SSE 的 `data:` 行。
    - 返回工具结果里第一个 text 内容，按 JSON 解析得到的 dict；解析失败时返回 `{'text': 原文}`。
    - 不导入仓库里的 hook。
  - `sync_hindsight(core: str, state_dir: Path, conn_path: Path, call=mcp_call) -> int`
    - 先 `call('get_document', {'document_id': 'personal-principles'}, conn_path)`。
    - 如果返回中能找到 `metadata.sha256`（包括嵌套在 `document` 下的情况），且与本地内容一致，就打印"Hindsight 已是最新"，返回 0。
    - 返回含 `error` 且包含 `not found` 时，视为需要上传。
    - 其他情况或异常则退回比较 `state.json` 里的 `hindsight` 字段。
    - 需要上传时调用 `call('retain', {...Global Constraints 规定的参数..., 'content': core, 'context': '个人工程约束（单一源头副本）'}, conn_path)`，成功后在 `state.json` 里写 `hindsight: <sha256>`，返回 0。
    - 任何异常：向 `hindsight-sync.log` 追加一行 `<CST ISO 时间> <异常类型>: <消息>`，消息中出现的 token 先替换为 `[REDACTED]`；然后返回 2。

- [ ] **Step 1：写失败测试**（`call` 用桩函数记录调用）
  - `test_skip_when_server_hash_matches`：桩函数对 get_document 返回 `{'metadata': {'sha256': sha}}`，结果返回 0，且未调用 retain。
  - `test_upload_when_not_found`：桩函数对 get_document 返回 `{'error': "Document 'personal-principles' not found"}`；只调用 retain 一次，参数中 `document_id`、`update_mode`、`tags`、`metadata` 与 Global Constraints 完全一致；`state.json` 的 `hindsight` 等于 sha。
  - `test_failure_logged_without_token`：`conn_path` 中 token 为 `'tok-SECRET-123'`；桩函数抛出 `RuntimeError('bad tok-SECRET-123')`。结果返回 2；日志恰好新增 1 行，含 `[REDACTED]`，不含 `tok-SECRET-123`；捕获的 stdout、stderr 中也不含该 token。
  - `test_missing_connection_file`：`conn_path` 不存在时，真实调用 `mcp_call` 的路径返回 2，并写入日志。
- [ ] **Step 2：** 运行 `python3 -m unittest tests.test_principles_hindsight -v`，预期 FAIL。
- [ ] **Step 3：** 实现。`main` 在 `--hindsight` 时调用 `sync_hindsight(core_text, state_dir, home/'.config/hindsight/connection.json')`。
  - 最终退出码取分发与 Hindsight 两者中的最大值。
  - 分发结果不受 Hindsight 失败影响。
- [ ] **Step 4：** 同上命令，以及 `tests.test_sync_principles`，预期全部 PASS。
- [ ] **Step 5：** 提交，信息为 `feat(sync): Hindsight 固定文档同步`。

### Task 5：仓库镜像与恢复脚本

**Files:**
- Rename: `codex/instructions.md` → `codex/AGENTS.md`（`git mv`）
- Modify: `claude/CLAUDE.md`、`codex/AGENTS.md`、`hermes/SOUL.md`
  - 新内容 = 本机对应文件当前的 Hindsight 段（从 `<!-- hindsight-memory-rules-begin -->` 到 end 行，逐字照抄）+ 空行 + `EMPTY_BLOCK` + `\n`。
  - 本机 SOUL.md 当前与 CLAUDE.md 相同，无 Hermes 特有内容，所以只有 Hindsight 段加空块。
- Delete: `claude/rules/`（`git rm -r`）
- Modify: `scripts/restore_configs.py`
  - 第 61–62 行：删除 rules 的复制逻辑。
  - 第 64 行：Codex 文件列表改为 `('config.toml', 'AGENTS.md', 'hooks.json')`。
  - `restore()` 末尾：若 `resolve_env(None, home/'.config/personal-principles', REPO/'core/env')` 成功，就执行 `sync_principles.main(['--home', str(home), '--apply'])`；否则打印 `约束块留空：运行 scripts/sync_principles.py --env <名称> --apply`，不算失败。
- Test: `scripts/test_portable_configs.py`

**Interfaces:**
- Consumes：`sync_principles.EMPTY_BLOCK`、`block_of`、`resolve_env`、`main`。

- [ ] **Step 1：写失败测试**（追加到 `PortableConfigsTest`）
  - `test_mirrors_hold_empty_block`：三个镜像 `block_of(...) == EMPTY_BLOCK`，并且都含 `hindsight-memory-rules-end`。
  - `test_codex_mirror_keeps_direct_connect_line`：`codex/AGENTS.md` 包含 `不启用 SSH 回环转发`。
  - 在 `test_restore_from_other_directory` 中补断言：`(home/'.codex/AGENTS.md').is_file()`，`not (home/'.codex/instructions.md').exists()`，`not (home/'.claude/rules').exists()`。
- [ ] **Step 2：** 运行 `cd scripts && python3 -m unittest test_portable_configs -v`，预期新增断言 FAIL。
- [ ] **Step 3：** 完成重命名、镜像重写、删除 rules、修改 restore。
- [ ] **Step 4：** 同上命令，预期全部 PASS。另外运行 `python3 -m unittest discover -s tests -v`，确认全部 PASS。
- [ ] **Step 5：** 提交，信息为 `fix(restore): Codex 恢复 AGENTS.md，镜像改为空约束块，移除第三方 rules`。

### Task 6：本机迁移（有人工闸门）

**Files:**
- Modify（本机）：`~/.claude/CLAUDE.md`、`~/.codex/AGENTS.md`、`~/.hermes/SOUL.md`

- [ ] **Step 1：** 把三个文件备份到 `~/.config/personal-principles/backups/<stamp>-pre-migration/`。
- [ ] **Step 2：** 删除旧的个人段落，只保留 Hindsight 段：
  - CLAUDE.md、SOUL.md：删除第 12 行（`# Hermes Agent 指令规范`）至文件末尾；
  - Codex：删除 `## 意图对齐与开工硬门禁` 一节。
- [ ] **Step 3：** 运行 `python3 scripts/sync_principles.py --env wsl`（dry-run），**把差异给用户看，等待确认**。
- [ ] **Step 4：** 用户确认后运行 `--env wsl --apply`，预期返回 0；再运行 `--check`，预期返回 0。
- [ ] **Step 5：** 运行 `--hindsight`，预期返回 0；再用 Hindsight `recall`，以 query `个人工程约束 项目文档 ITERATION` 能召回该文档内容。同时用 `get_document` 查看返回结构；若不含 metadata，在 ITERATION 中注明 Hindsight 判断改为依赖本地 state。
- [ ] **Step 6：** 新开一次 `claude -p` 和一次 `codex exec`，都问"列出你看到的个人工程约束第 5 节标题"，确认回答引用了第 5 节内容。Hermes 只核对文件内容，在 ITERATION 中写明"未实测"。

### Task 7：卸载 everything-claude-code 与清理

- [ ] **Step 1：** 运行 `cp -a ~/.claude/rules ~/.config/personal-principles/backups/<stamp>-claude-rules/`，然后用 `diff -r` 确认与源一致。
- [ ] **Step 2：** 运行 `rm -r ~/.claude/rules/common ~/.claude/rules/typescript`；若 `~/.claude/rules` 为空则用 `rmdir` 删除；再 `rmdir ~/.claude/skills/learned`（空目录才会成功）。
- [ ] **Step 3：** 把 `~/project/everything-claude-code` 的 `git status` 和是否有未推送提交展示给用户，**询问是否删除**。用户同意后才删除。
- [ ] **Step 4：** 把 `~/project/hermes-local-agent-configs` 的 4 处改动 `git diff` 给用户看，将有用的部分并入本仓库，**删除前询问**。
- [ ] **Step 5：** 修改 `~/.claude/projects/-home-advancer/memory/MEMORY.md`：
  - 时区那一行改为 `统一 CST（UTC+8）`；
  - agy 那一行末尾加 `（已失效：~/.local/bin/agy 不存在）`。
- [ ] **Step 6：** 运行 `mkdir -p ~/project/CLIProxyAPI/docs && mv ~/project/CLIProxyAPI/ITERATION.md ~/project/CLIProxyAPI/docs/`，然后在 `~/project/CLIProxyAPI/.git/info/exclude` 中追加 `docs/ITERATION.md`。最后运行 `git -C ~/project/CLIProxyAPI status --short`，确认输出中不出现该文件。

### Task 8：ITERATION 与提交

- [ ] **Step 1：** 在 `ITERATION.md` 底部追加 `## 2026-12-08 个人约束总站、项目文档模板与 everything-claude-code 卸载` 条目，含背景、变更、验证、遗留四节。
  - 遗留一节写明：Windows/GCP/沙箱环境文件待补；`mcore-client.js` 明文 token 复制待处理；`~/AGENTS.md` 中 Hindsight 段重复加载；仓库 hook IP 白名单过时。
- [ ] **Step 2：** 只暂存本次的条目，不带入他人未提交的 2026-11-25 条目：
  - 用 `git show HEAD:ITERATION.md` 加上本次条目，生成新的 blob（`git hash-object -w --stdin`）；
  - 再用 `git update-index --cacheinfo 100644,<blob>,ITERATION.md` 放入暂存区；
  - 用 `git diff --cached ITERATION.md` 确认只含本次条目。
- [ ] **Step 3：** 运行 `git diff --cached --name-only`，确认 `README.md`、`docs/hindsight-initializer.md`、`hermes/config.yaml` 不在其中。
- [ ] **Step 4：** 用 `git commit` 提交，信息为 `docs(iteration): 个人约束总站落地记录`，结尾附 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`。不推送。
