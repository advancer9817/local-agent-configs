# Local Agent Configs

为 **Codex、Claude Code、Hermes** 管理本地配置，并接入统一的 **Hindsight 长期记忆**：提问时自动召回历史背景，回答后自动收集会话和产物，由服务端整理入库，供后续对话检索使用。

仓库同时包含历史资料导入界面、服务端入库扩展、账号与数据仓访问管理，以及各客户端的规则和辅助插件。

## 主要功能

| 功能 | 实际行为 | 实现位置 |
| --- | --- | --- |
| 跨客户端共享长期记忆 | 三个客户端接入同一 Hindsight Bank，通过自动召回和 MCP 工具使用已有记忆 | `apps/hindsight-session-ingest/hindsight-hook.py`、各客户端配置 |
| 自动采集会话 | 每轮结束提交完整用户/助手对话；补传被中断、压缩等情况下未由 Stop 覆盖的内容，跳过未变化的内容 | 共享钩子、Hermes `hindsight-memory` 插件 |
| 自动收集交付产物 | 收集会话中明确引用、位于允许目录内且符合规则的变化产物，每轮最多 3 份，随会话一起上传 | `session_documents.py`、`ingest_safety.py` |
| 服务端整理与入库 | 清洗会话、缓存分段笔记、生成多段主线概览；解析并提炼文档产物，再交给 Hindsight 提取记忆 | `apps/hindsight-session-ingest/server/` |
| 历史会话与文档导入 | 界面选择来源、扫描、确认上传原件、查看服务端预览，再次确认入库；可注册客户端 MCP | `apps/hindsight-initializer/` |
| 账号、令牌与数据仓权限 | 控制台登录、账号管理、令牌发放/吊销、按 Bank 授予只读/读写/管理权限、审计及 API 鉴权开关 | `server/access_gateway.py`、`server/access_store.py`、`server/access_console/` |
| 脱敏配置备份与恢复 | 分别管理三个客户端的模型路由、规则、钩子、插件清单等模板，恢复时解析 HOME 路径并备份被覆盖文件 | `claude/`、`codex/`、`hermes/`、`scripts/restore_configs.py` |

共享的是可检索的历史知识与经验。各客户端仍使用自己的会话文件、模型配置和运行目录；实时会话上传、历史资料导入与配置恢复分别有独立入口。

## 记忆如何工作

```mermaid
flowchart TD
    A[Codex / Claude Code / Hermes] -->|提问| R[共享钩子调用 MCP recall]
    R -->|注入历史背景| A
    A -->|回合结束：完整会话与变化产物| G[访问网关与入库队列]
    G --> S[会话：清洗、分段笔记缓存、主线概览与校验]
    G --> D[产物：解析去噪与 LLM 提炼]
    S --> H[Hindsight 原生 retain]
    D --> H
    H --> M[(长期记忆)]
    M --> R
```

客户端负责采集、预检、传输和召回，不调用提炼模型、不在本地转换 Office，也不轮询入库任务。模型和文档处理在服务端执行。

同一会话沿用同一文档身份；服务端处理最新版本，复用已完成的稳定段笔记，避免每次从头整理长会话。提炼失败时保留已发布版本，重试耗尽后标记 `degraded`，可手动重试。上传被接受不等于 retain 已完成。

| 客户端 | 自动召回入口 | 自动上传入口 |
| --- | --- | --- |
| Codex | `UserPromptSubmit` | `Stop`、`Interrupt`，下一条提问时后台补传遗漏轮次 |
| Claude Code | `UserPromptSubmit` | `Stop`，下一条提问时后台补传遗漏轮次 |
| Hermes | 插件 `pre_llm_call` | 插件 `post_llm_call`，`on_session_end` 补传 |

Hermes 插件读取 `state.db` 中的会话，调用与 Codex、Claude 相同的共享钩子，适用于 `hermes serve`。不使用旧 shell 记忆钩子作为当前安装入口。

完整处理流程、重试状态、格式支持与服务端部署说明见 [会话与产物入库](apps/hindsight-session-ingest/README.md)。

## 安装或升级日常记忆接入

先安装所需智能体，并准备可用的 Hindsight 服务及入库扩展。本仓库不安装智能体程序，也不会通过客户端安装命令部署服务端。

```bash
git clone https://github.com/advancer9817/local-agent-configs.git
cd local-agent-configs
```

已有共享连接配置的电脑，在仓库根目录执行：

```bash
python3 apps/hindsight-session-ingest/install.py

# 也可只处理指定客户端
python3 apps/hindsight-session-ingest/install.py --agents codex,claude,hermes
```

默认识别本机已有的客户端配置目录；支持 `CODEX_HOME`、`CLAUDE_CONFIG_DIR`、`HERMES_HOME`。安装器会备份修改的文件，保留其他钩子，安装共享模块并注册对应事件；Hermes 插件安装后会尝试自动启用。

首次接入可用本机私有令牌文件创建连接配置，将示例文件路径替换为实际路径：

```bash
python3 apps/hindsight-session-ingest/install.py \
  --agents codex,claude,hermes \
  --api-url http://35.194.237.91:18888 \
  --bank agent-memory \
  --token-file /path/to/private/hindsight-token
```

令牌也可通过 `HINDSIGHT_TOKEN` 或交互输入提供。安装器创建连接配置时要求非空令牌；已有配置且未传 `--api-url` 时保留原连接，不自动迁移地址或 Bank。

安装完成后：

- 重启运行中的客户端；Codex 新增或变化的钩子需在客户端确认信任。升级会保留已存在的 Codex Hindsight 钩子定义，并补充缺少的事件。
- Hermes 若提示插件未启用，执行 `hermes plugins enable hindsight-memory` 后重启。
- MCP 工具注册需另外配置或使用初始化应用；`install.py` 安装自动召回/上传钩子，不注册智能体的 MCP 服务器。

### 当前连接与本地文件

以下按 **2026-11-06 本机配置**核对；各电脑部署状态需分别检查。

| 项目 | 当前值 |
| --- | --- |
| Hindsight API | `http://35.194.237.91:18888`，公网直连，不启用 SSH 回环转发 |
| Bank | `agent-memory` |
| Hindsight MCP | `http://35.194.237.91:18888/mcp/agent-memory/` |
| 共享连接配置 | `~/.config/hindsight/connection.json` |
| 共享钩子及依赖 | `~/.local/lib/hindsight/` |
| 上传哈希状态与调用日志 | `~/.local/state/hindsight-hooks/`，日志为 `events.jsonl` |

连接配置使用 `api_url`、`bank_id`、`mcp_url`、`mcp_token` 等字段，不纳入 Git；可通过 `HINDSIGHT_CONNECTION_FILE` 指定其他文件。当前钩子和安装器的地址白名单为 `http://127.0.0.1:<port>` 与 `http://35.194.237.91:<port>`，其他地址需先调整实现。

部分模板仍保留回环地址：`codex/config.toml`、`hermes/hindsight/config.json`。恢复脚本不会改写网络 URL，使用当前部署时需将相关连接改为上表地址，并核对智能体自己的 MCP 配置。旧迁移脚本、隧道工具与历史记录不作为当前安装步骤。

## 历史会话与文档初始化

[Hindsight 初始化应用](apps/hindsight-initializer/README.md) 提供 Windows WebView2 独立窗口/浏览器模式，以及 Linux 本机网页。

1. 配置 Hindsight 地址、Bank 和认证，选择 Codex、Claude Code、Hermes 历史目录或文档目录。
2. 扫描并选择来源，明确确认上传原件到服务端准备区。
3. 查看服务端生成的提炼与核验预览，再次确认入库。
4. 按需备份并注册所选客户端的 MCP，重启客户端。

初始化应用不保存模型密钥，也不安装日常实时钩子。准备上传与确认入库是两个步骤；扫描本身不联网。

**当前限制：** 初始化应用仅允许 HTTPS 远程地址或 HTTP 回环地址，不能直接连接当前的 `http://35.194.237.91:18888` 公网地址。使用此应用需提供可用的 HTTPS 服务入口；日常 Python 钩子已支持上述公网 HTTP 直连。两者尚未统一，不能视为当前部署下的一键接入工具。

源码构建需要 Go 1.26，在仓库根目录执行：

```bash
bash apps/hindsight-initializer/build.sh
```

产物位于 `output/hindsight-initializer/`。构建脚本验证依赖并运行 Go 测试，再交叉构建 Windows/Linux 程序。Windows WebView2/DPAPI 行为需在真机单独验收。处理边界见 [接入说明](docs/hindsight-initializer.md)。

## 客户端配置与辅助插件

| 目录 | 纳管内容 |
| --- | --- |
| `claude/` | Claude Code 设置、全局指令、通用/TypeScript 规则、插件清单和状态栏脚本；状态栏展示模型、耗时、输出速率、上下文及 Git 等信息 |
| `codex/` | Codex 模型提供方、权限、MCP、全局指令与钩子模板 |
| `hermes/` | Hermes 配置、SOUL/AGENTS、记忆模板、Hindsight 配置、自定义插件与 gate 技能 |

仓库还收录以下辅助实现，需按各自依赖和客户端环境安装：

- `hermes/plugins/external-agents/`：提供 `claude_code_exec`、`codex_exec` 工具，以及 `/claude`、`/codex` 命令；调用本机 CLI，返回执行结果、耗时和 Git 变更信息。
- `hermes/plugins/gate-control/`、`scripts/gate`：提供交互门禁与工具排版注入的开关入口。
- `scripts/notify_weixin_ilink.py`：Hermes 回合结束的微信 iLink 通知脚本，依赖本机通道配置与凭据。
- `scripts/cc-switch-wslg-fix/`：cc-switch 在 WSLg 下的输入环境修复工具，使用前阅读其 [说明](scripts/cc-switch-wslg-fix/README.md)。

这些文件存在于仓库不代表已在每台电脑启用。插件清单也不会替代实际安装。

### 恢复脱敏配置模板

恢复入口需要 Python 3.11+；Hermes YAML 恢复额外需要 PyYAML。Linux/WSL 在仓库根目录按需选择：

```bash
bash scripts/restore_to_codex.sh
bash scripts/restore_to_claude.sh
bash scripts/restore_to_hermes.sh
```

也可直接执行 `python3 scripts/restore_configs.py codex`（或 `claude`、`hermes`）。模板中的 `./` 以目标用户 HOME 为基准，恢复工具会解析路径；不要直接复制模板。

- 支持 `--home <目标用户目录>`、`--target <配置目录>`，默认目标为 `<home>/.<agent>`。shell 入口可用 `PYTHON` 选择解释器。
- 覆盖前备份至目标目录的 `backups/restore_<时间>/`，备份范围为将覆盖的文件。
- Claude/Codex 恢复会复制 3 个共享钩子模块，但不创建真实连接配置；Codex 模板尚不包含 `Interrupt`，完整事件需再运行 `install.py`。
- Hermes 恢复会写配置/记忆模板并复制门禁与通知脚本，**不安装插件目录**；实时记忆插件仍需通过 `install.py` 安装。
- 模型路由、权限和规则会被模板覆盖，恢复前先审查；脱敏凭据需在本机补齐，信任记录与钩子授权由客户端重新建立。

可先用临时 HOME 检查恢复结果。`--target` 只改变配置目录，共享模块的位置由 `--home` 决定：

```bash
preview_home="$(mktemp -d)"
bash scripts/restore_to_codex.sh --home "$preview_home"
```

## 仓库结构

```text
local-agent-configs/
├── apps/
│   ├── hindsight-initializer/       # 历史资料导入界面与 MCP 注册
│   └── hindsight-session-ingest/    # 日常记忆接入与服务端处理
│       ├── install.py
│       ├── hindsight-hook.py
│       ├── hermes-plugin/hindsight-memory/
│       └── server/                  # 入库队列、提炼、网关与访问控制台
├── claude/                         # Claude Code 配置、状态栏
├── codex/                          # Codex 配置、指令、钩子
├── core/                           # 个人工程约束源头、环境文件、项目文档模板（见 core/README.md）
├── hermes/                         # Hermes 配置、记忆模板、插件与技能
├── scripts/                        # 配置恢复、路径解析及环境辅助工具
├── docs/                           # 接入说明与历史设计材料
└── ITERATION.md                    # 迭代历史
```

## 凭据、数据与升级

Git 忽略真实 `.env`、认证文件、令牌、数据库、会话目录、日志、缓存、虚拟环境、构建产物及初始化运行状态；模板使用 `<REDACTED>` / `[REDACTED]` 占位值。真实客户端连接配置不随仓库分发。

日常采集和初始化导入会传输内容。产物上传的凭据正则检测默认关闭，可用 `HINDSIGHT_UPLOAD_CREDENTIAL_CHECK=1` 开启；服务端正文脱敏不代表上传原件已脱敏，上传前需检查来源范围。

`git pull` 仅更新源码。共享钩子需重新安装，初始化程序需重新构建/分发，服务端模块需单独部署，运行中的客户端需重启。旧脚本、存档插件和历史文档保留的方案不等于当前功能或运行状态。

## 验证

配置恢复和客户端钩子的离线回归，在仓库根目录执行（配置恢复测试需要 PyYAML）：

```bash
python3 scripts/test_portable_configs.py
python3 -m unittest discover -s apps/hindsight-session-ingest -p 'test_*.py'
```

服务端测试依赖 Hindsight API 环境，命令见 [模块说明](apps/hindsight-session-ingest/README.md)；初始化应用的 Go 与浏览器测试见其 [README](apps/hindsight-initializer/README.md)。离线测试通过不代表真实上传、生产升级或其他电脑验收完成。
