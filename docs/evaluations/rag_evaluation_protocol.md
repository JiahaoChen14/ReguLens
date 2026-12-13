# RAG · Active

主路径为完整 Agent 的 Stage 10 C。按每个实际轮次保留 Candidate@100、Reranker@20、Selected@10（正文预算4096）和各次 Generation request 四个独立集合。首轮与最终轮另报。按真实返回块截前 K 再展开实际可见原子和 XML 区间，去重但不填补排名。禁止把未发送正文算进生成证据。

1. 必需组之间 AND，同组多个等价路径 OR，路径中所有有效英文证据区间 AND。匹配按 CELEX、版本、坐标、必要引文覆盖及登记映射。一个结构块可覆盖多组。未登记的替代需复审后另版重算。[已删除文本](../../evaluation/datasets/candidate/v2/deleted.jsonl)不计。
2. Evidence Group Coverage = 完成的必需组数 / 必需组数。Candidate Recall、Reranker Recall、Selected Evidence Recall 和 Context Recall 分别取四阶段覆盖率，最后一项取实际发送片段。Candidate FullRecall@K 是前 K 所有必需组完成的题数 / 有必需组且可观测题数。每阶段可同法报 FullRecall。冻结 Stage 10 Chunk Recall 单列。
3. Context Precision = 包含至少一个已登记相关区间的发送片段数 / 发送片段数，辅助证据可相关但不增必需组分子。重复片段另报。Citation Source Availability = 能由发送给生成器且带可解析引用别名的原文组成完整路径的必需组 / 必需组。Context Token Usage 见效率协议。
4. request、source_evidence、projection_inputs、atomic_mapping、selected_chunk_ids 和 context_delta 取自 [12.2A](../handoffs/stage_12_2A.md)。已观察空召回有目标时为零，缺轨迹为 null。历史 legacy_projection 只列诊断。未标注的语义相关性单独复核。
