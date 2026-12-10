# core：个人约束唯一源头

本目录是个人工程约束的唯一源头。各工具的全局指令文件只是它的副本。

| 文件 | 作用 |
|---|---|
| `AGENTS.md` | 通用约束，与机器无关；同时同步到 Hindsight 文档 `personal-principles` |
| `env/<环境>.md` | 每种运行环境一份，只写该环境真实存在的路径（交付目录、仓库位置等） |
| `templates/` | 新项目的固定 4 份根目录文档模板（`README.md`、`AGENTS.md`、`STATUS.md`、`ITERATION.md`） |

## 分发到哪里

`scripts/sync_principles.py` 把 `AGENTS.md` + `env/<环境>.md` 渲染成一个标记块：

```
<!-- personal-principles-begin -->
……
<!-- personal-principles-end -->
```

标记块写进本机三个文件，放在 Hindsight 段之后：

- `~/.claude/CLAUDE.md`
- `~/.codex/AGENTS.md`
- `~/.hermes/SOUL.md`

仓库镜像（`claude/CLAUDE.md`、`codex/AGENTS.md`、`hermes/SOUL.md`）只保留空标记块。恢复配置时由脚本填充，避免仓库里存两份正文。

## 怎么改

1. 只改本目录下的文件，不要在目标文件的标记块里手改。手改会被检测到，下次同步时脚本拒绝覆盖。
2. 先看差异：`python3 scripts/sync_principles.py --env <环境>`（默认只演示，不写文件）。
3. 确认后写入：`python3 scripts/sync_principles.py --apply`。首次运行需带 `--env`，之后会记住。
4. 检查漂移：`python3 scripts/sync_principles.py --check`（有差异时退出码为 1）。
5. 同步 Hindsight：加 `--hindsight`。内容没变时不会重复上传。

备份、状态和日志都放在 `~/.config/personal-principles/`。

## 为什么这样写

- 自动加载的文件会进入每次会话，所以这里只写规则；解释放在本文件里。
- 环境文件分开写，是因为运行环境不止一种（WSL、Windows、GCP、云端沙箱），交付路径各不相同。
- Hindsight 里的副本只作为参考兜底。召回内容会被标成历史背景，不能替代把约束写进各工具。
