# Hindsight 接入与处理边界

源码：[初始化应用](../apps/hindsight-initializer/README.md)、
[会话与服务端处理](../apps/hindsight-session-ingest/README.md)。

## 两种入口

| 入口 | 用途 | 本机职责 |
| --- | --- | --- |
| 初始化应用 | 新电脑接入、历史会话与文档整理、MCP 注册 | 扫描、预检、传输、展示远端预览及确认 |
| 日常钩子 | Codex/Claude/Hermes 每轮召回与上传 | 收集会话与变化产物、安全预检、一次提交 |

初始化应用不安装实时钩子；恢复配置脚本和 `apps/hindsight-session-ingest/install.py` 为独立入口。
Hermes 实时接入由安装器部署 `hindsight-memory` 插件，调用三客户端共用的钩子；模板恢复不安装该插件，也不创建真实客户端连接配置。

当前日常钩子直连 `http://35.194.237.91:18888`，Bank 为 `agent-memory`，不启用 SSH 回环转发。
初始化应用仅允许 HTTPS 远程地址或 HTTP 回环地址，尚不能直接使用此公网 HTTP 地址；需提供可用的 HTTPS 入口。

初始化器默认使用 `agent-memory`，但保留已保存的明确连接配置，不自动改写或迁移旧库。

## 服务端流程

```text
客户端原件 -> 访问网关鉴权与数据仓授权 -> 入库扩展与任务库
  会话：清洗 -> 分段笔记缓存 -> 多段主线概览与校验 -> 原生 retain -> completed
  产物：解析去噪 -> LLM 压缩 -> 原生 retain -> completed
  初始化会话：同一套会话整理 -> 预览 -> 用户确认 -> 原生 retain
  初始化文档：批量解析与提炼 -> 独立核验 -> 预览 -> 用户确认 -> 原生 retain
```

历史会话逐条发送至 `/sessions`，通过 `auto_commit=false` 保持二次确认；只有声明 `session_preview` 能力的服务端才允许接收。普通文档仍走 `/archives`，不会把不同会话合成一份摘要。Hermes 已压缩轮次从存留原文恢复，不把生成的压缩摘要当作原始对话再次整理。

客户端不保存模型密钥，不解析 Office，不调用模型。原件被安全检查拒绝时需提供安全副本，不绕过预检上传。
客户端配置的访问令牌只用于 Hindsight，模型连接和密钥由服务端管理。
会话提炼失败不提交原文，也不覆盖已发布版本；自动重试耗尽后标记 `degraded`，可手动重试。

## 构建与验证

```bash
bash apps/hindsight-initializer/build.sh
cd apps/hindsight-initializer
go test -race ./...
go vet ./...
go build -o /tmp/hindsight-setup-test .
SETUP_BINARY=/tmp/hindsight-setup-test node ui_test.cjs
```

源码可交叉构建 Windows/Linux，Windows WebView2、DPAPI 和各外部客户端仍需在目标电脑验收。
构建产物、运行状态、页面授权和连接凭据不纳入 Git。
