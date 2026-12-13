# Stage 03.2 · 双语检索评测交接

> **Historical** · 新评测遵循 [Evaluation Framework V2](../evaluations/README.md)。

## 可复用数据

- 原始区保留 GitHub 固定提交中的三个 JSONL 文件、许可、引用及来源哈希。派生区包含 123 对英文原题与项目中文译文，以及固定快照下的逐引用 Gold 映射。 [原始数据](../../data/evaluation/external/eu_ai_act_qa_original/) · [双语问题](../../data/evaluation/external/eu_ai_act_qa_bilingual/questions.json) · [Gold 映射](../../data/evaluation/external/eu_ai_act_qa_bilingual/gold_mapping.json)
- 可评分题 110 道。12 道无答案题带四模式双语候选和分数，可用于设计 Stage 04 的证据充分性判断。通过 `question_id` 将结果的 `cases` 与双语问题和 Gold 映射连接起来。可通过固定快照 API 按 `chunk_id` 取原文。 [逐题结果](../evaluations/stage_03_2_bilingual_results.json)
- `m04` 保留用于历史版本追溯。使用 `s15`、`m12` 评估 Stage 04 时，现行证据和适用日期例外应优先于原始参考答案。第 51 条第 2 款证据中的指数须从 Formex 来源定位核对。 [映射与版本审计](../evaluations/external_benchmark_mapping.md)

## 复现

在项目根目录运行。准备步骤读取活动快照并校验冻结参数和原始数据哈希。正式运行还需要现有 Qdrant Collection 和两个 CUDA 模型。服务与环境路径见 Stage 03 交接。 [Stage 03 环境](stage_03.md)

```powershell
$py = 'G:\AI\envs\regulens\python.exe'
& $py scripts/evaluate_external_benchmark.py --prepare-only
& $py -m unittest discover -s tests -v
& $py scripts/evaluate_external_benchmark.py --output data/retrieval/stage_03_2_rerun.json
```

默认正式输出为 `docs/evaluations/stage_03_2_bilingual_results.json`。指定 `--output` 可保留已交付的历史运行。逐题数据保存返回顺序、四路原始分数、最终分数、Gold 命中及耗时。汇总以 110 道可回答题计算质量指标，按 122 道实际检索题计算总体延迟。两条语言轨按 ID 配对。

Stage 04 可继续复用 `Retriever.retrieve` 的分路查询接口。当前英文 BM25 输入来自配对原题。后续引入面向真实用户问题的英文检索线索时，应重新验证跨语言落差。无答案样本的候选分数提供阈值探索数据。如果基于这些样本开发规则，需预先保留未参与调参的测试样本，按题意及共享 Gold 分组处理潜在泄漏。

[Stage 03.2 实验报告](../evaluations/stage_03_2_bilingual_report.md)
