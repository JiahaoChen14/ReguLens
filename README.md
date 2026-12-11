# ReguLens

ReguLens 是面向欧盟《人工智能法案》的法律研究 Agent。它在 EUR-Lex 官方英文语料上检索证据，支持中文和英文提问，以中文输出带英文原文引用的回答。条款位置、证据 ID 和引用片段可回查到固定知识快照。

Stage 10 在 13 道冻结多跳题的 26 条语言轨上，以双索引、双语目标规划和覆盖选择完成首轮检索评测。候选完整召回 **26/26**，重排前 20 **25/26**，最终前 10 **22/26**，最终 Chunk Recall **93.59%**。日常默认路径使用 Legacy Agent 和 Atomic Index。

## 文档

- [文档总入口](docs/README.md) · 项目介绍、架构、实验、运行与各阶段交接
- [环境与使用](docs/setup_and_usage.md) · 安装、索引验证、命令和回滚
- [Stage 10 冻结复算](docs/setup_and_usage.md#stage-10-replay) · 精确配置、索引与模型身份、冻结输入和运行命令
- [实验历程](docs/experiments.md) · Stage 01–10 的结论、比较口径与原始报告
- [Stage 11 收尾交接](docs/handoffs/stage_11.md) · 文档变更、验证结果与后续建议
