# Benchmark 来源与版本 · Active

审计单位是上游 ID。完整 [123 行清单及审查](../../evaluation/datasets/candidate/v2/audit.jsonl) 中 upstream 保留整条原对象并附 file，含 id、type、question、reference、gold_units、gold_refs、可选 evidence、probe、stale、amended_by 及 topic。缺摘录为 null，不推造原始引文。question_type 优先本地题型，否则 topic 或原 type；hop_type 来自上游。legacy 数组为当前 ID、题文、答案、定位和划分，空数组表示未进 v1。不要据旧运行出现过的 ID 推断已选。

|上游文件|题答写作依据|单跳 / 多跳 / 拒答|有引文题|v1 组 / 行|
|---|---|---|---|---|
|qa_set.jsonl|2024-07-12 原刊|21 / 12 / 12|0|22 / 37|
|qa_amended.jsonl|2026-07-27 修订|9 / 2 / 0|11|0 / 0|
|qa_extended.jsonl|2026-07-27 整合|61 / 6 / 0|67|8 / 9|

- [GitHub 固定提交](https://github.com/aghasalim/eu-ai-act-rag/tree/0b10dff415e219add516b5b628e9ac753baae268) 的本地 checkout 与[项目备份](../../data/evaluation/external/eu_ai_act_qa_original/provenance.json)三文件 JSON 行逐对象相同。版本以该 revision 和文件 SHA-256 表示。[HF 数据卡](https://huggingface.co/datasets/aghasalim/eu-ai-act-qa)用于核查发布口径，未假设其动态版本字节一致。题和答案年代依 [METHODS](https://github.com/aghasalim/eu-ai-act-rag/blob/0b10dff415e219add516b5b628e9ac753baae268/notes/METHODS.md)、[AMENDMENTS](https://github.com/aghasalim/eu-ai-act-rag/blob/0b10dff415e219add516b5b628e9ac753baae268/notes/AMENDMENTS.md) 和仓库说明按批次标注，无逐题创作时间。上游 122 题口径只去掉 m04，110 道有答案，不代表其余答案全部完整。
- [questions.json](../../data/evaluation/external/eu_ai_act_qa_bilingual/questions.json) 实为 123 组，英文问题和 reference 均与备份一致，query_zh 是项目衍生。其 corpus_version 表示目标库。真正选择来自 [v1 draft.2](../../evaluation/datasets/agent_quality_v1.jsonl)，Dev 15 组 21 行（中15英6），Locked Test 15 组25行（中15英10），40 行可答、6 行旧拒答。中英文问题均与映射一致。46 行 reference_answer 均含中文，16 个英文输入也用中文答案。[draft.3](../../evaluation/datasets/agent_quality_v1.0.0-draft.3.jsonl) 是独立 Dev 候选，25 条 Test 含行尾相同。
- 署名 Aghasalim Mustafazada，题答使用 [MIT](../../data/evaluation/external/eu_ai_act_qa_original/LICENSE)。法规 © European Union，来源与复用见 [NOTICE](../../data/evaluation/external/eu_ai_act_qa_original/NOTICE)。中文及修订为本项目 AI 衍生。
- [输入输出摘要](../../evaluation/datasets/candidate/v2/manifest.json) 绑定实际数据和快照。公开题存在模型预训练曝光，Stage 04、08–10 等还曾用于实验，尤其 m12、a04、a11、x71 等。Locked 仅约束本次起的调参与回放，不能宣称全新盲测。
