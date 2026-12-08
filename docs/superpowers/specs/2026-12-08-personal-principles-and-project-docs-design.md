# 个人工程约束总站与项目文档体系 设计

日期：2026-12-08（CST）
状态：待批准
范围：本机（WSL，`/home/advancer`）。Windows 端 Hermes、GCP 端 Claude/Codex 不在本轮范围。

## 1. 意图

用户需要**一份属于自己、可复用、换任何编程工具都自动遵循**的工程约束，以及一套**统一的项目文档规范**。现状的问题：

- 个人约束散在三处且已漂移：`~/.claude/CLAUDE.md` 与 `~/.hermes/SOUL.md` 相同；`~/.codex/AGENTS.md` 只有其中一部分（缺红线、交付路径、ITERATION 规则）；配置仓库里的镜像又是更旧的版本。
- 项目里的 AGENTS.md / CLAUDE.md 多数是上游作者或工具生成的，不是用户自己的沉淀。
- Claude Code 额外加载第三方 everything-claude-code 规则，要求生成 PRD 等文档、强制 TDD 80% 覆盖率，与用户"最小改动、先确认再动手"冲突，导致 Claude 与 Codex/Hermes 行为不一致。

## 2. 目标 / 非目标 / 反目标

目标：
1. `local-agent-configs/core/` 成为个人约束唯一源头，一条命令分发到 Claude Code、Codex、Hermes，并同步一份到 Hindsight。
2. 定义 7 份项目文档模板（根目录 AGENTS.md + docs/ 下 6 份）及维护规则，规则本身写进全局约束，任何工具都会照做。
3. 停用并卸载 everything-claude-code，有用条款吸收进全局约束。
4. 修复配置仓库中 Codex 恢复路径错误（`instructions.md` → `AGENTS.md`）。

非目标：
- 不改上游仓库已有的 AGENTS.md / CLAUDE.md。
- 不迁移老项目根目录已有的 TODO.md / ITERATION.md。
- 不改 Hindsight hook（`~/.local/lib/hindsight/hindsight-hook.py`）与 Hindsight 接入段落。
- 不处理 Windows / GCP 端（需推送仓库后在各机器运行同一脚本，推送需用户另行授权）。
- 不为文档设长度或条目上限。

反目标（即使"能跑"也算失败）：
- 同步脚本静默覆盖用户在目标文件里的手改。
- 个人记录被提交进他人仓库、随 PR 外流。
- 凭据出现在仓库、Hindsight、日志或终端输出里。
- 各工具读到的约束版本不同。

## 3. 约束

- 只用 Python 标准库；测试用 `unittest`（仓库现有惯例，pytest 未安装）。
- 时间一律 CST（Asia/Shanghai，UTC+8），格式 `YYYY-MM-DD`，需要时刻时带 `+0800`。
- 写任何目标文件前先备份；默认只演示差异（dry-run），`--apply` 才写。
- Hindsight token 只从 `~/.config/hindsight/connection.json` 读取，不打印、不写日志。
- 提交只在本地，不推送。提交前在本仓库 ITERATION.md 底部追加条目。

## 4. 考虑过的方案

| 方案 | 做法 | 结论 |
|---|---|---|
| **A. 单一源头 + 标记块分发（选用）** | 源头在 `core/`，脚本把内容写进各工具全局文件里的 `<!-- personal-principles-begin/end -->` 之间；Hindsight 存一份副本 | 三个工具都只认纯文本文件，标记块不破坏文件其余内容（Hindsight 段、Hermes 人设）；与现有 `hindsight-memory-rules` 标记块同一套路 |
| B. 软链接到源头 | `~/.claude/CLAUDE.md` 等直接链到 core | 各文件还有工具专属内容，整文件链接做不到；Windows 端软链接不可靠 |
| C. `@import` 引用 | CLAUDE.md 写 `@core/AGENTS.md` | 只有 Claude Code 支持，Codex、Hermes 不认 |
| D. 只放 Hindsight | 靠召回 | 召回按相关性、可能漏；召回内容被 hook 标成"不可信历史背景"，没有约束力 |

Hindsight 同步方式也比较过：固定文档 ID 整篇替换（选用）；directive 只影响 reflect；mental model 是派生摘要会偏离原文。

## 5. 已决定的设计

### 5.1 目录结构（local-agent-configs）

```
core/
  AGENTS.md                      通用个人约束（唯一源头，与机器无关）
  env/                           每种运行环境一个文件（用户选定方案 B：手写、一目了然）
    wsl.md                       WSL（本机）：交付路径、仓库路径
    <其他环境>.md                 清单待用户确认，见 5.3
  templates/
    AGENTS.md                    项目根目录模板
    docs/OVERVIEW.md
    docs/ARCHITECTURE.md
    docs/STATUS.md
    docs/TODO.md
    docs/ITERATION.md
    docs/decisions/0000-template.md
  README.md                      为什么这样写、怎么改、怎么同步（解释放这里，不进自动加载内容）
scripts/sync_principles.py       分发 + 漂移检查 + Hindsight 同步
tests/test_sync_principles.py
```

### 5.2 `core/AGENTS.md` 正文（草稿，实施时按此落地）

````markdown
# 个人工程约束

## 1. 基本原则
- 高危破坏性操作（rm -rf、git reset --hard、git push --force、删除库表、终止生产或守护进程等）先与用户确认。
- 最小改动：只做与当前任务直接相关的最小闭环改动，不顺手重构无关代码，不引入未要求的抽象。
- 写新代码前先找现有实现和成熟库，能复用就不自己写。
- 外部输入在边界处校验；错误显式处理，不静默吞掉。

## 2. 沟通与开工
- 默认中文，说人话，客观专业。
- 回应或动手前先查可用技能；有适用的流程类技能（如 brainstorming、systematic-debugging）就按它执行。
- 新功能、行为变更、代码修复或目标模糊的任务：先只读探索、讲清方案，得到用户明确同意（确认、同意、开工）后再写入或修改。
- 已批准任务范围内更新 STATUS.md、TODO.md、ITERATION.md，不需再次确认。
- 时间一律用 CST（Asia/Shanghai，UTC+8）。

## 3. 安全红线
- 未经用户明确授权，不向远端 git push。
- 不在对话、日志、代码或配置中暴露凭据和密钥，一律写成 [REDACTED]。
- 不安装本地后台服务和第三方虚拟网卡驱动（TUN/TAP 等）。
- 不在 Windows 桌面生成未经要求的快捷方式或临时文件。

## 4. 交付物
- 给人看的方案、评审、口径对比等交付物：做成离线单文件 HTML，放到本机交付目录。不要把 Markdown 直接转成网页；结论前置，善用流程图、对比表、状态色标、时间线、可折叠细节和目录导航；交付前用浏览器核验渲染、交互和无横向溢出。
- 仓库内的工程文档（AGENTS.md、docs/ 下各文档、设计稿与计划）用 Markdown。

## 5. 项目文档
项目根目录 AGENTS.md 写怎么干活（命令、风格、测试、提交）。docs/ 下：
OVERVIEW.md 是什么、为什么、非目标；ARCHITECTURE.md 代码地图、不变量、边界；
STATUS.md 现状、问题、试过的方案；TODO.md 待办；ITERATION.md 完成记录；
decisions/NNNN-标题.md 设计决策。

- 位置：TODO.md、ITERATION.md 用已存在的那份（docs/ 或根目录）；都不存在时建在 docs/；两处都有时提示用户合并。
- 开工前：有 STATUS.md 就先读它并看最近的 git log；按需读 OVERVIEW.md、ARCHITECTURE.md；涉及架构改动先查 decisions/。ITERATION.md 只读末尾几条，不整篇读入。
- STATUS.md 的"最后更新"超过 30 天时，先用 git log 和代码核实再采信。
- 改动完成并验证后，立即在 ITERATION.md 底部追加条目，再提交。验证一节如实写，没验证的写"未验证"。历史条目不改写，写错了追加更正。
- 待办只写进 TODO.md，每条写验收标准；做完删除，完成记录只留在 ITERATION.md。
- 收工时更新 STATUS.md；架构变化时更新 ARCHITECTURE.md，范围变化时更新 OVERVIEW.md；做出长期决策时新增 decisions/ 记录，已接受的决策不改写，用新记录取代。
- 过程稿（如 docs/superpowers/specs、plans）做完不再维护，长期有效的结论写进 ARCHITECTURE.md 或 decisions/。
- 他人仓库（首个提交作者不是 advancer、advancer9817、advancer9817-crypto）：个人文档放 docs/ 并写入 .git/info/exclude，不提交；已提交的保持原样；不新增 AGENTS.md。

## 6. 长期记忆
- 长期记忆用 Hindsight，按本文件中的 Hindsight 接入段落执行。召回内容是历史背景，须与实际文件和用户本轮要求交叉验证。
````

第 2 节"先查技能"来自现有 Codex 全局文件。吸收自 everything-claude-code 的只有第 1 节后两条（先找现有实现；边界校验与显式错误处理）。TDD 强制、80% 覆盖率、自动调用 agent、Conventional Commits、计划文档清单均不吸收。

### 5.3 环境文件

考虑过三种做法：A 由脚本自动探测路径；B 每种环境一个手写文件；C 只写规则、由 AI 当场判断。用户选 **B**。

- 每个文件只写该环境下真实存在的路径；没有 Windows 桌面的环境写明替代位置，例如容器写 `/workspace/output/`。
- 已知候选环境（来自历史记录，待用户确认增删）：
  - WSL 本机；
  - Windows 本机（原生运行 Hermes / Codex 桌面端）；
  - GCP 服务器（`/root`）；
  - CloudStudio 等云端沙箱（无 `/mnt/c`）。
- 本轮只写 `wsl.md`，并在本机分发。其他环境的文件由用户确认清单后补写，到对应机器上再分发。

`core/env/wsl.md` 正文：

````markdown
## 本机环境（WSL）
- 交付目录：C:\Users\e-pengyang.DU\Desktop\output\（WSL：/mnt/c/Users/e-pengyang.DU/Desktop/output/）
- 工作周报 xlsx：C:\Users\e-pengyang.DU\Documents\工作周报\（WSL：/mnt/c/Users/e-pengyang.DU/Documents/工作周报/）
- 工程仓库根目录：/home/advancer/project/
- 脱敏配置仓库：/home/advancer/project/local-agent-configs/（管理 Hermes、Claude Code、Codex 配置；个人约束源头在其 core/ 目录，改源头后运行 scripts/sync_principles.py）
````

### 5.4 项目文档模板

全部放 `core/templates/`，供新建项目时复制；老项目按需补，不强制。

**AGENTS.md**（项目根目录，工具自动读取）
```markdown
# AGENTS.md
## 项目概述
一两句话；详细见 docs/OVERVIEW.md。
## 构建与运行
## 测试
## 代码风格
## 提交与 PR
## 安全注意
```

**docs/OVERVIEW.md**
```markdown
# 项目总览
## 一句话定位
## 背景与问题
## 用户与场景
## 目标
## 非目标
## 核心功能
## 系统边界与外部依赖
## 成功标准
## 术语表
```

**docs/ARCHITECTURE.md**（只写很少变化的内容）
```markdown
# 架构
## 鸟瞰
## 技术栈与约束
## 入口
## 代码地图
（"做 X 的东西在哪"；写文件和类型名，不放链接）
## 架构不变量
（常以"不存在什么"表达，如"领域层不依赖 HTTP"）
## 边界
## 横切关注点
## 运行与部署（可选）
## 本项目编码约定
```

**docs/STATUS.md**（只保留当前状态，每次收工覆盖更新）
```markdown
# 状态
最后更新：YYYY-MM-DD

## 当前焦点
## 最近变更
（指向 ITERATION.md 的条目，不复述）
## 下一步
（1–3 条，均已在 TODO.md 中）
## 已知问题
（现象、影响、临时绕开办法；要修的事进 TODO.md）
## 进行中的决策与试过的方案
## 注意事项
## 功能状态（可选，有明确功能清单的项目才用）
| 功能 | 状态 | 验证方式 |
|---|---|---|
```

**docs/TODO.md**
```markdown
# 待办

## 进行中
- [ ] 事项 —— 验收标准：……

## 待办
### P0 必须做
- [ ] 事项 —— 背景；验收标准：……
### P1 应该做
### P2 可以做

## 搁置
- 事项 —— 搁置原因
```
规则：不写迭代编号、不引用 ITERATION；做完删除。

**docs/ITERATION.md**（只追加，最新在底部）
```markdown
# 迭代记录

## YYYY-MM-DD 标题

### 背景
为什么做；问题与证据。

### 变更
- 新增：……
- 变更：……
- 修复：……
- 移除：……
- 安全：……

### 验证
跑了什么、结果如何；没验证的写"未验证"。

### 遗留
没做完的部分（同时写进 TODO.md）。
```
标题用日期 + 标题，编号可选（并行分支上编号会撞）。老项目保留各自原有格式。变更分类参考 Keep a Changelog，但顺序相反：最新的追加在底部。

**docs/decisions/0000-template.md**（Nygard 格式 + MADR 的"考虑过的方案"）
```markdown
# NNNN. 标题（名词短语）

- 状态：提议 | 已接受 | 已废弃 | 已被 NNNN 取代
- 日期：YYYY-MM-DD

## 背景
## 考虑过的方案
## 决策
我们将……
## 后果
正面、负面、中性都写。
```

每类信息只放一处：

| 信息 | 唯一位置 |
|---|---|
| 给人看的介绍 | README.md |
| 命令、风格、测试、提交 | AGENTS.md |
| 是什么、为什么 | docs/OVERVIEW.md |
| 结构与不变量 | docs/ARCHITECTURE.md |
| 当前状态 | docs/STATUS.md |
| 待办 | TODO.md |
| 完成记录 | ITERATION.md |
| 决策理由 | docs/decisions/ |

### 5.5 分发目标

| 目标 | 内容 |
|---|---|
| `~/.claude/CLAUDE.md` | Hindsight 段 + 约束块 |
| `~/.codex/AGENTS.md` | Hindsight 段 + 约束块 |
| `~/.hermes/SOUL.md` | Hindsight 段 + 约束块（Hermes 也拿完整约束） |
| 仓库镜像 `claude/CLAUDE.md`、`codex/AGENTS.md`、`hermes/SOUL.md` | Hindsight 段 + **空**约束块（只留标记），避免仓库里存两份正文 |
| Hindsight 文档 `personal-principles` | 只含 `core/AGENTS.md`（不含本机环境） |

约束块格式：
```
<!-- personal-principles-begin -->
<!-- 由 local-agent-configs/core 生成；改源头后运行 scripts/sync_principles.py，不要在这里手改 -->
（core/AGENTS.md 内容）
（core/env/<env>.md 内容）
<!-- personal-principles-end -->
```
标记块放在 Hindsight 段结束标记之后；没有 Hindsight 段时放在文件开头。

一次性迁移：三个全局文件里原有的个人段落（CLAUDE.md / SOUL.md 第 1–5 节、Codex 的开工门禁节）由实施时手工删除，换成约束块。脚本不负责识别旧段落。旧段落内容已逐条核对：除上文明确不吸收的部分，全部收进 `core/AGENTS.md` 或 `core/env/wsl.md`。Codex 的"先查技能"规则收进第 2 节。

仓库镜像重建：三个镜像中的 Hindsight 段一律照抄**本机正在使用**的版本，不沿用仓库里的旧版。例如 Codex 段里"直连 34.81.3.60、不启用 SSH 回环转发"这一行，旧镜像里没有，按旧镜像恢复会丢失。Hindsight 段本身不改，只是让镜像与本机一致。

### 5.6 `scripts/sync_principles.py`

```
python3 scripts/sync_principles.py [--env NAME] [--apply] [--check] [--force] [--hindsight]
```

- **选环境**：`--env` 指定；不指定则读 `~/.config/personal-principles/env`；都没有就报错并列出 `core/env/` 下可选项。首次 `--apply` 时把 env 名写入该文件。（主机名是通用的 `ubuntu`，不可靠，所以不用主机名判断。）
- **默认（dry-run）**：渲染约束块，对每个目标打印统一差异，不写。
- **`--apply`**：
  - 写前备份到 `~/.config/personal-principles/backups/<YYYYmmdd-HHMMSS>/`。
  - 原子写入（临时文件 + rename），保留原权限。
  - 写后把每个目标块的 sha256 记入 `~/.config/personal-principles/state.json`。
- **防覆盖手改**：目标里现有块的 sha256 与 state 记录不一致（说明有人手改过），该目标拒绝写入并打印差异，除非加 `--force`。首次运行没有记录、目标里也没有块时，直接写入。
- **`--check`**：只检查，不写。有以下任一情况就退出码 1：
  - 任一目标块与渲染结果不一致；
  - 仓库镜像不是空块；
  - 目标缺少标记。
- **`--hindsight`**：
  - 判断是否需要上传：对 `core/AGENTS.md` 算 sha256，与服务端文档比较（优先用 `get_document` 读出的 metadata 里的 sha256）；拿不到再与本地 state 比较。
  - 不同才调用 MCP `retain`，参数如下：
    - `document_id=personal-principles`
    - `update_mode=replace`
    - `tags=["personal-principles","source:local-agent-configs"]`
    - `metadata={"source":"local-agent-configs/core/AGENTS.md","sha256":…,"client":"sync_principles"}`
  - MCP 客户端自写（约 50 行，参照 `apps/hindsight-session-ingest/hindsight-hook.py` 的 `mcp_call` 写法：禁用代理，同时支持 JSON 和 SSE 响应），不 import 仓库里的 hook，因为它的 IP 白名单是旧的。
  - 失败时退出码非 0，并把时间与错误（不含 token）追加到 `~/.config/personal-principles/hindsight-sync.log`，不声称成功。
- 输出中不得出现 token；测试里专门断言这一点。

### 5.7 `restore_configs.py` 修改

- Codex 文件列表改为 `('config.toml', 'AGENTS.md', 'hooks.json')`。仓库内 `codex/instructions.md` 用 `git mv` 改名为 `codex/AGENTS.md`，内容改为 Hindsight 段 + 空约束块。
- 恢复完成后调用 `sync_principles.py --apply`（沿用同一 `--env` 解析），把空块填满。
- 不再复制 `claude/rules/`：该目录随 everything-claude-code 一起删除。

### 5.8 卸载 everything-claude-code

本机装的内容已全部盘点，与源仓库文件逐个比对一致，没有用户改动。卸载步骤：

1. 备份 `~/.claude/rules/` 到 `~/.config/personal-principles/backups/<stamp>/claude-rules/`。
2. 删除 `~/.claude/rules/common/`（10 个文件）、`~/.claude/rules/typescript/`（5 个文件）；若 `~/.claude/rules/` 随之变空则一并删除。
3. 删除空目录 `~/.claude/skills/learned/`。
4. 删除仓库镜像 `local-agent-configs/claude/rules/`。
5. `~/.claude.json` 中 `githubRepoPaths` 的那条索引是 Claude Code 自己的记录，不处理。
6. 源仓库 `~/project/everything-claude-code`（180M，有未提交的删除）：执行到这一步时**单独请用户确认**是否删除。

### 5.9 其他清理

- `~/project/hermes-local-agent-configs`：与主仓库同一 remote、同一提交（223a5c0），有 4 处未提交改动。处理顺序：
  1. 先给用户看差异；
  2. 有用的改动并入 `local-agent-configs`；
  3. 删除前单独确认。
- `~/.claude/projects/-home-advancer/memory/MEMORY.md` 的时区索引行，从"统一 UTC"改为"统一 CST（UTC+8）"，与正文一致。
- `agy_cli_installed.md` 记忆过时（`~/.local/bin/agy` 已不存在），在索引里标注已失效。
- CLIProxyAPI 根目录未提交的 ITERATION.md，按"他人仓库"规则移到 `docs/ITERATION.md`，并写入 `.git/info/exclude`。

## 6. 验证

- 单元测试（临时 HOME）覆盖以下场景：
  - 渲染；
  - 首次插入（有 / 无 Hindsight 段）；
  - 幂等；
  - 手改拒绝与 `--force`；
  - `--check` 退出码；
  - env 解析；
  - 备份；
  - 镜像空块检查；
  - token 不出现在输出中；
  - Hindsight 的 hash 未变时不上传（MCP 调用打桩）。
- 实际运行顺序：
  1. 跑 dry-run，把差异给用户看；
  2. 用户同意后 `--apply`；
  3. 跑 `--check`，结果须为 0；
  4. `--hindsight`，然后 `recall` 能召回该文档。
- 新开 Claude、Codex 会话各一次，确认读到约束块。Hermes 是否读到只核对文件内容；未实测的写"未验证"。

## 7. 留给实施者的

- `core/README.md` 的具体措辞。
- 差异输出格式、日志格式。
- MCP 客户端的超时与重试细节（遵循"失败不重试刷屏，记录后退出"）。
- `get_document` 能否取回 metadata：不行就退回本地 state 比较，并在 ITERATION 里写明。

## 8. 范围外发现（只报告，不处理）

- `memorycore/mcore-client/mcore-client.js` 第 1261–1265 行：`updateClaudeConfig` 把完整 `~/.claude/settings.json`（含明文 `ANTHROPIC_AUTH_TOKEN`）复制到本仓库的 `claude/settings.json`，而本仓库有 GitHub 远端。当前文件是占位符；提交 83564e6（2026-09-22）曾写入一个 13 字符的非占位值，与当前 token 不同，需用户人工确认。
- `~/AGENTS.md` 与 `~/.claude/CLAUDE.md` 各有一份 Hindsight 段，Claude Code 在 home 下会加载两次。
- 仓库内 `apps/hindsight-session-ingest/hindsight-hook.py` 的 IP 白名单是旧地址；用它重装会让召回失效。
- Hermes 的 `superpowers-intent-gate.py` 每轮注入的开工门禁与约束第 2 节重复，内容一致，暂不处理。
