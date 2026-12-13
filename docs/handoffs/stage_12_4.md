# Stage 12.4 · 知识库修复与 Agent Baseline

> 以下保留历史方案或结果。当前以 [Python 指标与 Codex 离线评分流程](../evaluations/README.md) 为准。DeepSeek API 尚未接入。

2026-12-12 在 Windows 本机完成。完整运行方式和 64 道题的 ID 见[评测入口](../evaluations/README.md)。测试使用 Dev 的 a05、a08、u01、u03。尚未运行全量 Dev 或 Test。

```powershell
Set-Location -LiteralPath 'G:\AI\ReguLens\ReguLens'; & 'G:\AI\envs\regulens\python.exe' -X utf8 -m evaluation.baseline --split dev
```

## 修改清单

以下路径相对仓库根。开始时存在未提交的 Stage 12 工作，本表只记录本次实际变动。

| 文件 | 内容 |
|---|---|
| src/regulens/legal_structure.py | FORMEX 结构删除指令匹配、原始定位保留、删除区间留痕 |
| data/processed/current.json、data/processed/snapshots/34dbf33d…/ | 发布新快照，含 SQLite、法律节点、引用、块、问题清单、空双语映射及构建报告 |
| data/retrieval/regulens_eu_ai_act/ 和对应 _structural/ | 本地新 BM25 文件、新 Dense 清单、原始 Dense 清单归档。Qdrant 另建物理集合 |
| src/regulens/retrieval_data.py、retrieval_config.py、retrieval.py、scripts/evaluate_stage10.py | 历史回放显式指定快照与归档清单，日常检索仍读取活动指针 |
| evaluation/benchmark.py、evaluation/datasets/original_20260727.jsonl、.gitattributes | 根据 Stage 12.3 选择原题原答，重新映射条文并固定字节格式 |
| evaluation/baseline.py、evaluation/baseline_score.py | 运行完整图，逐题保存观察、语义请求和响应，计算引用、召回、工作流、拒答和效率，支持离线复算 |
| evaluation/run.py、evaluation/efficiency.py | 提取共用 Stage 10 C 配置，复用 observe 和原计量，统计单 Judge |
| evaluation/dataset.py、evaluation/annotation_model.py、evaluation/reviews/historical/pilot.py、scripts/verify_stage12_3.py | 旧校验、注释工具和历史回放按原始快照读取，旧构建器在临时目录执行 |
| tests/test_baseline.py、tests/test_evaluation.py、tests/test_knowledge.py | 原题身份、划分、删除范围、原文位置、实际补检、拒答、离线绑定及历史发行版测试 |
| README.md、docs/setup_and_usage.md、docs/evaluations/README.md、本交接 | 当前命令、口径、限制、旧实验入口 |

未改 Agent 核心策略、提示词和生产默认配置。未覆盖上游文件、旧快照、旧发行版、冻结 Test 或历史实验。

## 来源与全量核验

英文 [2026-07-27 整合文本](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng) 的本地 FORMEX 文件有四对结构删除指令，对应[修订法第 1 条](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng)的 (9)(b)、(41)(a)、(42)。原 ElementTree 解析丢弃指令，内部文本进入节点、上级正文、SQLite 和索引。修复在计算源定位和事件序号后、生成节点前移除这些 XML 子树。Article 10(5) 涉及 7 个原子块，Annex I A.1、Annex VIII B.7 和 B.9 各 1 个。插入与替换后的有效正文照常保留。

| 验证 | 旧版 | 新版 |
|---|---:|---:|
| 法律节点 | 2746 | 2734 |
| SQLite 可检索原子块 | 1135 | 1125 |
| 正文及附件 / 原刊序言 | 955 / 180 | 945 / 180 |
| 原子 Dense 与 BM25 各自的已删块 | 10 | 0 |
| 结构 Dense 与 BM25 各自的含已删内容块 | 4 / 920 | 0 / 916 |
| SQLite integrity_check | ok | ok |

复查两个快照、两个检索视图的 BM25 倒排文档集和载荷。Qdrant 用 scripts/retrieval.py verify 及其 --structural 选项逐点检查 ID、载荷、维数及向量范数。原始 XML 哈希不变。其余原子 ID 全保留，正文发生两处变化。附件 I 标题移至首个有效项 A.2，既有渲染器在重建时将 Article 51(2) 的上标由旧显示 1025 恢复为 10^25。

- 旧快照为 `4d1dcc6a4601f5403d203578ae3ea6d4d1926620a7d8746d2e9f6374cd7c6afb`。已用历史选择路径校验其两个物理集合清单和 BM25 SHA-256。
- [新构建报告](../../data/processed/snapshots/34dbf33dcef86e05cc3daaaff35906fde12a0a9f9bbaa25c83a4334d956e1090/build_report.json)对应 `34dbf33dcef86e05cc3daaaff35906fde12a0a9f9bbaa25c83a4334d956e1090`。
- 新集合为 `regulens_eu_ai_act__34dbf33dcef8_2ca9c4423979` 和 `regulens_eu_ai_act_structural__34dbf33dcef8_88b0f15a76a0`。索引已在本机就绪，重复运行构建脚本会产生不同快照 ID，日常无需重建。

## 真实运行与限制

本机 Ollama 0.40.21 通过 /api/chat 调用 Agent `qwen3.5:9b-q4_K_M`（56671c2ab938）和唯一 Judge `qwen3:4b`（359d7dd4bcda）。原始采集位于 evaluation/runs/baseline_20261212_124443_588158。开发时发现小模型的拒答标签与理由可能不一致，调整了拒答量表。使用相同的四条已保存观察统一重评，历史试验分别保留。Judge 的语言和法律判断存在误差风险，不能视为专家定论。

[四题汇总](../../evaluation/runs/baseline_20261212_124443_588158_release/scores/summary.md) · [逐题结果](../../evaluation/runs/baseline_20261212_124443_588158_release/scores/results.json) · [运行清单](../../evaluation/runs/baseline_20261212_124443_588158_release/manifest.json)

- 可答题 a05 和 a08 均发布回答。a08 在跨引用后从命中 1/2 处参考条款提高到 2/2。u01 执行两次纠错检索后拒答。u03 仅给出收费背景，未明确告知无法提供报价。
- 6/6 引用通过定位和实际生成输入检查。共 30 次 Agent LLM 调用、6 次检索、4 次 Judge 调用。只说明链路可用，不能外推完整 Dev 得分。
- 97 项单测中 96 项通过，历史 Stage 06 的 snowballstemmer 测试跳过。另有 4 项原 V2 契约测试通过。历史两版 46 行数据及 Stage 12.3 派生文件校验通过。
- 最终评分与离线复算两个文件均逐字节相同。results.json SHA-256 为 `098d25019bd60c8bb548520e657272447d149b0e621d4f28b30cd17f31c07f74`。

```powershell
& 'G:\AI\envs\regulens\python.exe' -X utf8 -m evaluation.baseline --replay evaluation/runs/baseline_20261212_124443_588158_release
```
