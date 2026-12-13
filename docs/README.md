# ReguLens 文档

[Stage 12.4 知识库修复与 Baseline 实测](handoffs/stage_12_4.md) · [运行入口](evaluations/README.md)

> **Active** · 新评测遵循 [Python 指标与 Codex 离线评分流程](evaluations/README.md)。 [Stage 12.3 交接](handoffs/stage_12_3.md) · [12.1](handoffs/stage_12_1.md) · [12.2A](handoffs/stage_12_2A.md) · [12.2B](handoffs/stage_12_2B.md) · [12.2C](handoffs/stage_12_2C.md)

| 想了解什么 | 入口 |
| --- | --- |
| 解决的问题、语料范围和项目状态 | [项目总览](project_overview.md) |
| 数据、检索、Agent 与引文链路 | [当前架构](architecture.md) |
| 环境、日常命令和配置回滚 | [环境与使用](setup_and_usage.md) |
| Stage 10 的 22/26 如何复算 | [冻结复算](setup_and_usage.md#stage-10-replay) · [配置与版本快照](reproducibility/stage_10.json) |
| Stage 01–10 做了什么、哪些对照可比较 | [实验历程](experiments.md) |
| 本次文档整理、验收和已知限制 | [Stage 11 交接](handoffs/stage_11.md) |

## 阶段交接

- Stage 01–02 · [项目与下载](handoffs/stage_01.md)、[CELLAR 历史补遗](../README_CELLAR_ADDENDUM.md)、[Stage 02 原型](handoffs/stage_02.md)、[Stage 02.1 双语历史实现](handoffs/stage_02.1.md)、[活动英文知识库](handoffs/stage_02_english_only.md)
- Stage 03–05 · [混合检索](handoffs/stage_03.md)、[双语检索评测](handoffs/stage_03_2.md)、[LangGraph Agent](handoffs/stage_04.md)、[评测与人工复核协议](handoffs/stage_05.md)
- Stage 06–07 · [检索与证据交付实验](experiments.md#stage-06)、[外部架构与共同集对照](experiments.md#stage-07)
- Stage 08–11 · [双索引与原子引文](handoffs/stage_08.md)、[双语目标规划](handoffs/stage_09.md)、[证据覆盖与排序恢复](handoffs/stage_10.md)、[项目收尾](handoffs/stage_11.md)

[实验目录](../evaluation/runs/)保留原报告、数据和日志。原始运行目录和部分历史评测报告由 Git 忽略。迁移工作区时需随项目归档一并提供。历史交接按当时快照记录，当前操作以环境与使用页为准。
