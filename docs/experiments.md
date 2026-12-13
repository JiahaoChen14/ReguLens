# Stage 01–10 实验历程

此页汇集各阶段结论。历史报告保留当时的入口、预算和失败记录，原始排名和配置仍从运行目录回查。

## Stage 01–05 · 数据、检索与 Agent

| 阶段 | 主要产出 | 可查资料 |
| --- | --- | --- |
| 01 | 固定法规来源、版本、下载与文件校验。 | [交接](handoffs/stage_01.md) |
| 02 / 02.1 | 建立 FORMEX、法律节点、原文段、引用和快照。当前运行延续英文知识库，德语和对齐流程为历史记录。 | [历史原型](handoffs/stage_02.md) · [Stage 02.1](handoffs/stage_02.1.md) · [英文知识库](handoffs/stage_02_english_only.md) |
| 03 / 03.2 | 交付 Qdrant Dense、BM25、标准 RRF 和 BGE CE，以及中英文配对检索诊断。首轮消融发现更深的候选池仍可能在排序阶段丢失证据。 | [检索交接](handoffs/stage_03.md) · [双语评测](handoffs/stage_03_2.md) · [第一轮消融](retriever_round1_report.md) |
| 04 | 把检索接入 LangGraph，加入目标依赖、证据覆盖、改写、内部引用和可核验英文引文。 | [Agent 交接](handoffs/stage_04.md) |
| 05 | 拆分评测、回放和审核，形成结构化数据与协议。正式人工签核测试和 Judge 校准仍待完成。 | [评测交接](handoffs/stage_05.md) · [协议](evaluations/stage_05_protocol.md) |

<a id="stage-06"></a>

## Stage 06 · 检索与证据交付

四种检索模式复现了 104/104 个历史候选序列。候选扩深能补回部分缺失块，最终完整召回仍受排序约束。目标 CE 去掉拼接的原题后恢复了若干历史轨。固定席位、普遍添加父级上下文及兄弟补片缺少稳定收益。FORMEX 显示修复保留浮点运算指数及原文定位。Gold-aware 目标是诊断上界，独立盲拆与人工改写仍留作待测。 [原报告](../evaluation/runs/rag_stage06/report.md) · [汇总](../evaluation/runs/rag_stage06/summary.json) · [运行清单](../evaluation/runs/rag_stage06/manifest.json)

<a id="stage-07"></a>

## Stage 07 · 外部架构与共同集对照

将 ReguLens、Aghasalim 和 YiYang 的原生入口、同预算运行及共同语料组件对照分开报告。结果支持进一步验证按法律单元切块，并记录了候选阶段硬性单元上限造成的证据丢失。共同集是 13 道历史多跳题的 26 条语言轨。Stage 08 引用的历史 `reg_common_4096` 使用 RRF 200，后续 RRF 60 的受控对照按各自实测入口判读。 [原报告](../evaluation/runs/external_rag_benchmark/report.md) · [架构比较](../evaluation/runs/external_rag_benchmark/architecture_comparison.md) · [证据映射说明](evaluations/external_benchmark_mapping.md) · [运行清单](../evaluation/runs/external_rag_benchmark/manifest.json)

## Stage 08–10 · 双索引、双语规划和恢复

| 阶段 / 实测入口 | Candidate Full | CE@20 Full | Final Full | 主要结论 |
| --- | --- | --- | --- | --- |
| 08 · 规则式 Retriever，双索引 | 21/26 | 18/26 | 14/26 | 双索引、目标 CE、轮转与原子引文落地。 |
| 09 · 同索引同预算，Legacy 规则式 Retriever | 21/26 | 18/26 | 14/26 | 用 RRF 60 重跑 Stage 08 规则式入口。 |
| 09 · 冻结 Bilingual 计划直送 Retriever | 24/26 | 19/26 | 15/26 | 恢复 m12/en、m12/zh、x71/zh、m03/zh。六条原本完整轨退步。 |
| 10 A · 真实 Legacy Agent 首轮 | 20/26 | 11/26 | 8/26 | Legacy 在线 Agent 自带 LLM 计划和英文扩写。该入口与历史规则式入口不同。 |
| 10 B · 同一 Agent，重放双语计划 | 24/26 | 19/26 | 15/26 | 复现 Stage 09 B 的逐阶段指标和必要证据排名。 |
| 10 C · 同一 Agent，双语和证据恢复 | **26/26** | **25/26** | **22/26** | 保留四条重点修复，并恢复六条历史退步轨。最终 Chunk Recall **93.59%**。 |

Stage 10 三臂使用相同快照、双索引、模型、预算和首次检索边界。在 C 的同一 CE 排名上重放旧最终选择，完整轨仍为 22/26。覆盖选择将最终 Chunk Recall 从 91.03% 提至 93.59%，m06 英中各多交付一项。m05/en 相对真实 Legacy 首轮仍退步。四条未完整轨的缺失阶段见 [Stage 10 交接](handoffs/stage_10.md)。

- [Stage 08 交接](handoffs/stage_08.md) · [汇总](../evaluation/runs/stage08/measured/summary.json)
- [Stage 09 交接](handoffs/stage_09.md) · [汇总](../evaluation/runs/stage09/ab/summary.json) · [冻结双语计划](../evaluation/runs/stage09/ab/plans.jsonl)
- [Stage 10 交接](handoffs/stage_10.md) · [汇总](../evaluation/runs/stage10/ab/summary.json) · [逐题](../evaluation/runs/stage10/ab/cases.jsonl) · [逐证据诊断](../evaluation/runs/stage10/ab/focus_diagnostics.jsonl) · [选择反事实](../evaluation/runs/stage10/ab/selection_replay.json)
- [Stage 10 冻结复算](setup_and_usage.md#stage-10-replay)

> **Historical** · 新评测遵循 [Evaluation Framework V2](evaluations/README.md)。
