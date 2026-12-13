# 项目总览

ReguLens 帮助读者在长篇法规中找到回答一个问题所需的多处证据，覆盖诸如禁止行为、适用日期、分类条件、义务及处罚之间的关系。回答默认用中文，引用保持英文原文，并随证据 ID、法规版本和法律坐标返回。

## 为什么选 EU AI Act

官方英文法规提供可固定版本的来源。条、款、点、附件和序言有可解析的结构，能用来验证切块有没有割裂法律条件，并把引文定位到原文。同一个问题还可能同时涉及定义、义务、例外和适用日期，适合检验多跳研究是否交付了全部必要证据。对中文提问和英文语料的组合，也可以单独观察跨语言查询的损失。详见 [英文知识库报告](handoffs/stage_02_english_only.md)。

| 语料 | 当前范围 |
| --- | --- |
| 主语料 | EUR-Lex 英文整合版 `02024R1689-20260727`，英文版次 `001.001`，快照文档字段为 `001.001.0` |
| 补充 | 2024-07-12 英文原始公布版 `32024R1689` 的 180 条序言 |
| 历史材料 | 德语解析、德英对齐与混合语料检索保留供追溯。活动检索范围为英文 EU AI Act |

## 当前状态

| 状态 | 功能 |
| --- | --- |
| 已实现，默认路径 | FORMEX 入库和法律坐标、Atomic 检索、BGE-M3 / BM25 / RRF / Cross-Encoder、LangGraph 规划与证据审核、受限改写和内部交叉引用、英文逐字引文验证 |
| 已实现，显式开启 | Structural Index、Bilingual Target Planner、Evidence Recovery。Stage 10 最终结果使用三项开关及冻结双语计划 |
| 当前评测 | Python 计算确定性指标，Codex 在会话中逐题评分。Dev 已复评，Test 保持锁定。见[运行入口](evaluations/README.md) |
| 当前范围外 | GDPR 等其他法规、实时版本同步与外部法律引用自动扩展 |

项目以 Python、SQLite/JSONL、Qdrant、PyTorch/Transformers 和 LangGraph 为主。本地检索使用 BGE 权重，Agent 规划和证据审核支持 Ollama 或兼容接口。实测结论及剩余缺失见 [实验历程](experiments.md) 和 [收尾交接](handoffs/stage_11.md)。

> **Active** · 新评测遵循 [Evaluation Framework V2](evaluations/README.md)。
