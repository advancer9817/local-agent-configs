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
