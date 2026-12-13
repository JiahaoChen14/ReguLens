# Stage 12.1 · 评测框架审计与历史回放

> **Historical** · 新评测遵循 [Evaluation Framework V2](../evaluations/README.md)。

## 审计结论

Stage 05 已具备采集、冻结、回放和人工评分所需的主要组件。以当前 Gold 发行版实际运行，五条历史 Dev 回答和执行轨迹全部可离线回放，正式答案评分被 Draft 门禁拦截。现有材料可以复核引用定位、诊断法律答案问题并验证回放；法律正确性、完整性及 Judge 可靠性仍缺乏独立人工结果。Stage 10 的 **22/26** 是冻结样本在 Agent **首次检索结束时**的 Final@10 FullRecall。该运行停在覆盖审核、纠错、跨引用和回答生成之前。 [Stage 05 交接](stage_05.md) · [Stage 10 交接](stage_10.md) · [Stage 11 交接](stage_11.md)

本次使用现有 Python 3.11 环境及本地冻结语料。验证包含全量数据校验、既有单测、无模型回放和只读文件比对；回放导出使用临时目录。唯一仓库交付为本报告。

## 1. 现有架构

| 环节 | 入口与数据契约 |
| --- | --- |
| Dataset | `dataset.py` 用 Pydantic 检查题、语言轨、划分、目标依赖、证据路径及主张关系。加载时核对数据 SHA-256、上游输入、活动快照及本地官方原文定位。 |
| 采集 | `run.py` 按阶段采集独立 Retriever 结果、AgentState，以及查询扩展、纠错、交叉引用和生成证据。纯检索运行走 Retriever，工作流诊断可走 retrieval-only，生成／引文／拒答阶段走完整 Agent。 |
| 冻结与复用 | `settings.py` 记录知识身份、模型标识、部分检索配置、Prompt 文件哈希、代码和依赖。逐题写 `observations.json`，回放按快照、阶段、题 ID 及 `case_sha256` 绑定。人工审核以源 observations 文件 SHA-256 绑定。 |
| 指标 | `metrics.py` 和 `diagnostics.py` 提供确定性计算，`reviews.py` 校验人工标签，`ragas_eval.py` 提供可选 Judge，`scoring.py` 选择可评分样本、分发指标并标记坏例。 |
| 报告 | `report.py` 按整体、语言、跳数、题型导出分子、分母、有效题数、逐题均值、池化值和覆盖混淆矩阵。输出另含 `manifest.json`、`results.json`、`cases.csv`、`summary.md`、`bad_cases.json` 和 `review_schema.json`。 |

[总览](../project_overview.md) · [项目架构](../architecture.md) · [评测入口](../../evaluation/run.py) · [运行指纹](../../evaluation/settings.py) · [汇总实现](../../evaluation/report.py)

## 2. 已实现的指标与缺口

**确定性指标**使用冻结 Gold、快照和可观测轨迹计算。**人工指标**以独立审核标签为输入，计算过程可复现。**LLM-as-a-Judge** 单独计分，并保留模型及失败信息。运行中的 Coverage 和 Verifier 是 Agent 的预测或验收信号。

### Answer Quality

| 指标 | 类型与实现 | 审计 |
| --- | --- | --- |
| Answer Correctness | 人工。法律正确的发布主张 / 全部发布主张。 | 已实现。需独立核对官方法条；当前无可用正式分数。 |
| Answer Completeness | 人工。完整表达的 Gold 主张 / 预期 Gold 主张。 | 已实现。粒度由 Gold 主张决定，复合主张会让部分正确折成 0。应按题型明确必要限定及可接受的部分作答。 |
| Faithfulness | 人工 `answer_faithfulness` 按发布主张统计实际生成证据支持；Ragas `generation.faithfulness` 对回答重新切分陈述。 | 两套口径已实现。历史上下文为投影；切分、语言及引用文本可影响 Judge。法律正确性单独由人审官方快照。 |
| Unsupported Claim Rate | 人工。引用组合未充分支持的主张 / 全部发布主张。 | 已实现，是组合支持率的补数。引用组合支持与生成上下文支持有各自分母和标注。 |
| Answer Relevancy | Judge。Ragas 从回答反推问题，再比较嵌入相似度。 | 接口已实现。无对应人工相关性量表，实测仅有非法律烟测。 |

### Citation Quality

| 指标 | 类型与实现 | 审计 |
| --- | --- | --- |
| Citation Existence | 确定性。发布的主张–引用关系中，Chunk ID 能在快照找到的比例。 | 已实现。空引用分母为 null。 |
| Citation Correctness | 确定性。快照的 Article、paragraph、Annex、recital、CELEX、版本一致，且引文是 Chunk 原文的非空子串。 | 已实现这六个坐标字段和原文检查；逐点、XML 定位、source URL、主张支持分别需要其他证据。 |
| Citation Precision | 人工。标记完全支持的关系 / 所有实际发布的主张–引用关系。 | 已实现，另报四级支持分布。 |
| Citation Recall | 人工。确认的 Gold 主张–证据组关系 / 预期关系。 | 已实现，要求 Gold 主张标为完整，并关联坐标与原文通过的引用；可人工确认替代证据。这个分数受答案完整性影响。 |
| Claim-Citation Support | 人工。单对支持标签及整条主张的引用组合是否充分分别记录。 | 已实现。`citation_support_accuracy` 与 Precision 同公式；组合支持看 `claim_evidence_support`。 |

### Agent Workflow

| 指标 | 类型与实现 | 审计 |
| --- | --- | --- |
| Planning Accuracy | 人工语义目标一对一映射后，确定性计算 decomposition P/R/F1、过拆和漏拆率。 | 已实现对应度。缺逐题全对率，人工映射前无语义分。 |
| Dependency Accuracy | 在人工目标映射后统计方向正确的依赖边，输出 P/R/F1。 | 已实现边级对应度。缺逐题依赖图全对率；无边时部分分母为空。 |
| Coverage Accuracy | 人工逐目标逐检查点标签 × Agent 预测，计算一致率、各类及宏平均 P/R/F1。 | 已实现；`report.py` 在分组层汇总。应同步披露覆盖了多少可审检查点。 |
| False Covered Rate | 人工非 Covered 的检查点中，Agent 预测 Covered 的比例。 | 已实现；分母包括部分覆盖、缺失、冲突和不可答。 |
| Corrective Retrieval Success | 确定性。已触发改写且初始缺组的题，追踪实际改写批次并检查是否补齐，排除跨引用；另有人审 False Recovery。 | Stage 04 原合并规则下可用。观察器用 `round_robin` 和 Article Cap 重建前后候选，不能直接解释双索引与恢复策略实际交付的候选。触发与真正执行改写应分别计数。 |
| Cross-reference Evidence Gain | 确定性。校验 Stage 02 已解析边，统计新增且合并后保留的已标注 Chunk，并统计完整召回增量。 | 已实现原子证据口径。未标注的等价证据需复核；新增候选和最终答案使用该证据仍是不同观察点。 |

### Efficiency

| 指标 | 类型 | 审计 |
| --- | --- | --- |
| Input / Output Tokens | 确定性，依赖提供方计量 | AgentState、节点调用明细及运行总量已保存；缺逐题和分组效率指标。Agent 的 `reported_calls` 任一方向有值即加一，建议分别报告输入与输出计量覆盖率。Judge 用量独立记录。 |
| LLM Calls / Retriever Calls | 确定性 | 已记录 Agent 调用及独立检索／扩展对照调用的总量。缺逐题和分组导出。要分别统计图内调用、独立对照、Judge 及缓存命中。 |
| P50 / P95 Latency | 确定性 | 缺。已有逐题采集耗时，含独立检索与诊断，需单列 Agent 端到端墙钟时间。回放耗时只能用于评测开销。 |
| Node-level Latency | 确定性 | 每次实际节点访问的 `duration_ms` 已记录，缺按节点聚合和分位数。循环访问需保留次数；并发调用耗时求和不能替代墙钟时间。 |
| Retry Rate | 确定性 | 缺统一指标。已有 `schema_issues`、`generation_attempts`、`rewrite_count` 与节点轨迹；分开计算 schema 重试、重新生成及检索改写并标注分母。 |

[确定性指标](../../evaluation/metrics.py) · [流程诊断](../../evaluation/diagnostics.py) · [人审与评分](../../evaluation/reviews.py) · [评分分发](../../evaluation/scoring.py)

## 3. 历史产物清单

路径均相对仓库根目录。表中以独立实验或数据产物为行，同一个运行的导出文件继承其来源和题数。题数按原题／语言轨／执行记录区分。计数不会把回放副本当成新样本。

- **Full Replayable** 表示有完整发布回答和足够的结构化数据，现行 CLI 可绑定并离线回放已采阶段。正式评分仍需签核。
- **Answer-only** 表示有发布回答或拒答可人工阅读，部分文件也保有状态和节点记录；现行 CLI 无法直接绑定。
- **Retrieval-only** 包括检索、规划、候选和证据诊断，另列该数据是否能走 CLI。
- **Incompatible** 用于合成接口测试、执行错误及非问答运行产物。

### 指纹与配置索引

| 代号 | 归档中的值 |
| --- | --- |
| K | 英文快照 `4d1dcc6a4601f5403d203578ae3ea6d4d1926620a7d8746d2e9f6374cd7c6afb`，`data_sha256` 为 `92a8623a222e64cf716628c2a940f42c8c69286974f5e65d1a1ee893b7866424`。 |
| Q / QD | Ollama `qwen3:4b`。QD 有 Ollama digest `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`；Q 只有标签，缺精确模型版本。Stage 04 消融和 Stage 05 Agent 归档记录 context 12288。 |
| A | Stage 03 Atomic，BGE-M3 + BM25 + RRF 60 + BGE-Reranker-v2-M3，Dense/BM25 候选各 20，按原臂选择模式。Stage 04 A/B 无 LLM，C–E 用 QD。Stage 05 消融和大部分 smoke 的 Agent 最终 K=10、Article Cap=3，Top-1 诊断以 K=1 覆盖默认值。 |
| D | Stage 08–10 双索引，Atomic 1135／Structural 920、BGE-M3／BM25／BGE-Reranker-v2-M3、RRF 60、Candidate@100、目标 CE、Final@10、正文 4096 token；Stage 09/10 明列 CE@20，Stage 08 保留完整 CE 排名和 CE@20 指标。 |
| P | Stage 05 observations 及 Stage 04 全量复跑均保留 9 个 `prompt_sha256`。按 `object_digest` 聚合为 `08abdac8136d9e5700efff4fd0dacccc1ad8dbf8300715e4d4d3641b0ef0f36c`。 |
| P4 | Stage 04 Pilot、Holdout 各有 9 个 Prompt 文件哈希，分别聚合为 `57d2fc2d08c2790c53ef87ede991139d8e8f00197a71a1d5c6a452edfacfd95e`、`a67a8f70cd9f7f450b48af29b1eb423130e37d588c66f3484aa62b7dc99e8fef`。 |
| P9 | Stage 09 `planner.json.system_sha256` 为 `28532decc93bc3e4af45fc773765749c9f3de8e057a4d8bee1b38fd1b3799314`，仅覆盖规划 system 文本。Stage 10 可追溯该冻结计划输入和逐请求哈希，归档未单列全套 Prompt 文件哈希。 |

[Stage 04 实验](stage_04.md) · [Stage 05 实测报告](../evaluations/stage_05_report.md) · [Stage 08 双索引](stage_08.md) · [Stage 09 配置](stage_09.md) · [Stage 10 冻结指纹](../reproducibility/stage_10.json)

### Stage 05 可按原格式回放的产物

以下目录均在 `evaluation/runs/`，入口均为各目录的 `observations.json`。每个目录另存 `manifest.json`、`results.json`、`cases.csv`、`summary.md`、`bad_cases.json`、`review_schema.json`。七份 observations 都有 K、P、`complete=true`、匹配的逐题 digest 和空采集错误。表中「状态」指完整 AgentState，「耗时」指所有实际访问节点。

| 目录／实验 | 题 | LLM／检索 | 状态 | Answer | Claims / Citations | Generation context | Trace | In/Out | 节点耗时 | 类别／CLI |
| --- | ---: | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `stage05_dev_smoke` · 默认 E 全流程 | 5 | Q / A | 有 | 5 | 5 题均有 | 5 题均有 | 有 | 有 | 有 | Full Replayable / Dev Draft 通过 |
| `stage05_dev_smoke_review` · 默认 E 回放副本 | 5 | 同源 | 有 | 5 | 5 题均有 | 5 题均有 | 有 | 有 | 有 | Full Replayable / Dev Draft 通过 |
| `stage05_dev_top1` · E 改写／覆盖诊断 | 2 | Q / A，K=1 | 有，检索终态 | 空 | 空 | 无 | 有 | 有 | 有 | Retrieval-only / 已采四阶段通过 |
| `stage05_dev_top1_review` · Top-1 回放副本 | 2 | 同源 | 有，检索终态 | 空 | 空 | 无 | 有 | 有 | 有 | Retrieval-only / 同上通过 |
| `stage05_replay_check` · Top-1 单题纠错回放 | 1 | 同源 | 有，检索终态 | 空 | 空 | 无 | 有 | 有 | 有 | Retrieval-only / 仅 corrective 通过 |
| `stage05_expansion_control` · 查询扩展对照 | 1 | Q / A，E | 有，检索终态 | 空 | 空 | 无 | 有 | 有 | 有 | Retrieval-only / 仅 planning 通过 |
| `stage05_dev_bm25` · 原题 BM25 | 21 | 无 / Atomic BM25，K=1/3/5/10 | 无 | 无 | 无 | 无 | 无 | 无 | 无 | Retrieval-only / 仅 retrieval 通过 |

两个 `_review` 目录均为 Draft 回放导出，`reviews_sha256=null`。 [默认 E 原始观察](../../evaluation/runs/stage05_dev_smoke/observations.json) · [Top-1 原始观察](../../evaluation/runs/stage05_dev_top1/observations.json)

### Stage 04 消融与单题轨迹

| 文件 | 实验和规模 | LLM / 检索 / Prompt / 快照 | 字段与复用 |
| --- | --- | --- | --- |
| `docs/evaluations/stage_04_ablation_pilot.json` | Pilot，5 原题 × 2 语言 × 5 策略 = 50 | QD / A / P4 / K | Retrieval-only。存批次、覆盖、每题 latency、input/output 和调用计数；无完整 AgentState、answer、claims、citations、generation_context、execution_trace、节点耗时。缺 Stage 05 格式和 case digest，CLI 否。 |
| `docs/evaluations/stage_04_ablation_holdout.json` | Holdout，5 原题 × 2 × 5 = 50 | QD / A / P4 / K | Retrieval-only，字段和限制同 Pilot。 |
| `data/retrieval/stage_05_stage04_full.json` | 冻结 A–E 全量复跑，122 原题 × 2 × 5 = 1220 | QD / A / P / K | Retrieval-only，字段和限制同 Pilot。 |

下表每文件 1 题，路径均在 `docs/evaluations/stage_04_traces/`。共用记录项为完整历史 AgentState、非空 `answer`、input/output、`execution_trace` 和每次实际节点耗时。记录缺少明确的 `generation_context`、Prompt 文件哈希、运行级知识快照身份、observations 信封和 case digest，当前 CLI 均不可用。除 Mock 行外，环境字段记录 Q 和 Stage 03 CUDA BGE / Qdrant 1.20.3；两条 Budget 轨明确给出 K=1，其余逐次检索参数见轨迹。

| 文件（实验名称） | 终态 | Claims / Citations | 节点数 | 类别 |
| --- | --- | ---: | ---: | --- |
| `corrective_budget_final.json` | insufficient_evidence | 0 / 0 | 12 | Answer-only，拒答 |
| `corrective_budget_ollama.json` | insufficient_evidence | 0 / 0 | 7 | Answer-only，拒答 |
| `corrective_en.json` | verification_failed | 0 / 0 | 11 | Answer-only，拒答 |
| `corrective_en_final.json` | insufficient_evidence | 0 / 0 | 7 | Answer-only，拒答 |
| `corrective_en_ollama.json` | verification_failed | 0 / 0 | 11 | Answer-only，拒答 |
| `corrective_mock.json` | answered | 1 / 1 | 13 | Incompatible，模拟 LLM、Retriever 和 token，真实 Article 4 引用查找 |
| `multi_hop_en.json` | verification_failed | 0 / 0 | 11 | Answer-only，拒答 |
| `multi_hop_en_final.json` | answered | 2 / 2 | 9 | Answer-only |
| `multi_hop_en_ollama.json` | error | 0 / 0 | 3 | Incompatible，answer 为错误提示 |
| `multi_hop_en_quote_mismatch.json` | verification_failed | 0 / 0 | 11 | Answer-only，拒答 |
| `single_hop_zh.json` | verification_failed | 0 / 0 | 11 | Answer-only，拒答 |
| `single_hop_zh_final.json` | answered | 1 / 1 | 9 | Answer-only |
| `single_hop_zh_ollama.json` | insufficient_evidence | 0 / 0 | 17 | Answer-only，拒答 |
| `single_hop_zh_quote_mismatch.json` | verification_failed | 0 / 0 | 11 | Answer-only，拒答 |
| `technical_documentation_quote_mismatch.json` | verification_failed | 0 / 0 | 11 | Answer-only，拒答 |

### Stage 08–11 检索产物

下列产物均缺完整 AgentState、最终 answer、claims/citations 及 generation_context，均无法作为 Stage 05 observations 直接回放。表中 Prompt 为运行保存的口径。以 body token 度量证据预算，与 LLM input/output 分开。

| 主文件与同源产物 | 实验和规模 | LLM / 检索 / Prompt / 快照 | 轨迹、token、节点耗时 / 类别 |
| --- | --- | --- | --- |
| `evaluation/runs/stage08/atomic-regression/atomic_regression.json` | 原子回归，26 轨 × 4 检索模式，104 项匹配 | 无 / A / 不适用 / K，沿用冻结输入 | 排名核对，无 Agent trace、LLM token 或节点耗时 / Retrieval-only |
| `evaluation/runs/stage08/measured/` 下 `cases.jsonl`、`retrieval_traces.jsonl`、`summary.json`、`manifest.json` | 规则式双索引 Retriever，13 题、26 轨 | 无 / D / 不适用 / K | 检索通道、排序及检索总耗时；无 Agent trace、LLM token 或节点耗时 / Retrieval-only |
| 同目录 `production_entry_check.json` | x76/zh 单轨生产 Retriever 入口核对 | 无 / D / 不适用 / K | 6 项排序／选择检查；无 Agent trace、LLM token 或节点耗时 / Retrieval-only |
| 同目录 `coordinate_verification.json`、`structural_coordinates.json` 及 `stage08/knowledge-verification/` | 坐标、结构块及独立知识构建验证；非问答 | 无 / 结构定位 / 不适用 / 坐标见 measured，独立构建快照 `210ce0ca00d14ff5be87ca3b4de24e4af0c52e7821c04701c80c53c9eb5ea671` | 无问答字段 / Incompatible |
| `evaluation/runs/stage09/ab/` 下 `plans.jsonl`、`planner.json` | 冻结双语计划，13 题、26 轨 | Q / 双语目标输入 / P9 / 由关联检索清单绑定 K | 存目标及模型原始文本，缺调用 token／节点耗时及 Agent trace / Retrieval-only |
| 同目录 `cases.jsonl`、`retrieval_traces.jsonl`、`summary.json`、`manifest.json` | 规则式 A 对冻结双语 B，26 轨 × 2 = 52 | A 无 LLM，B 上游 Q / D / B 引用 P9 / K | 检索排名与检索总耗时，无 Agent trace、LLM token 或节点耗时 / Retrieval-only |
| `evaluation/runs/stage10/ab/` 下 `cases.jsonl`、`retrieval_traces.jsonl`、`summary.json`、`manifest.json` | 策略 E，Legacy A／冻结双语 B／恢复 C，26 轨 × 3 = 78 | Q / D，C 开 recovery / 逐请求哈希与 P9 计划链 / K | 保存首轮排序和 `planning` 切片，含 understand/decompose/expand 耗时。A 的 86 次规划调用均含 input/output；B/C 各 54 条调用记录、各 26 条有 input/output，其余来自无计量的冻结回复。无完整 execution_trace、整图节点耗时或生成用量 / Retrieval-only |
| 同目录 `agent_model_replies.jsonl` | 26 轨，86 条不同请求的缓存回复：understand 26、decompose 26、expand 34 | Q / D 的模型输入 / `request_sha256` / 关联 K | 保存请求数据及回复 input/output；无 AgentState 或节点时钟，无生成／验证回复；供 Stage 10 专用模型回复复算 / Retrieval-only |
| 同目录 `focus_diagnostics.jsonl`、`selection_replay.json` | 8 重点轨 × 5 路 = 40 条诊断；26 轨 C 选择反事实 | 继承 Stage 09/10 输入与配置 | 诊断含规划切片，选择反事实复用已保存排行；均无完整 execution_trace 或整图用量／耗时 / Retrieval-only |
| `evaluation/runs/stage11/verification/stage_10_replay.json` | Stage 10 复算核对，26 轨 × 3 臂 | 继承 Stage 10 | 历史复算的汇总比对，缺逐题 AgentState、token 与节点时钟 / Retrieval-only |

Stage 10 的 `retrieval_traces.jsonl` 中 78 行状态均为 `running`，对应停止点的状态。阶段 JSONL 按格式传入 `--replay` 时实际得到 `JSONDecodeError: Extra data`；即使转成 JSON，仍缺 `complete/manifest/cases` 的约定、逐题哈希及生成阶段数据。核对冻结清单列出的四个归档输出、四个冻结输入和运行清单，九项 SHA-256 全部匹配。此次未运行检索复算。 [冻结清单](../reproducibility/stage_10.json) · [首轮评测脚本](../../scripts/evaluate_stage10.py)

### 目录内其他基线、诊断与支持文件

以下条目均无法直接传入 Stage 05 CLI，均无 ReguLens 完整 AgentState、最终 answer、claims/citations、generation_context、完整 execution_trace 或节点级耗时。例外计量单列。

| 文件或归档 | 实验和规模 | LLM / 检索 / Prompt / 快照 | 复用 |
| --- | --- | --- | --- |
| `docs/evaluations/stage_03_2_bilingual_results.json` | 123 原题，110 映射、12 诊断、1 排除，英中两轨 | 无 / A 的四种检索模式 / 不适用 / K | Retrieval-only。历史 Recall 按完整引用组，中文 BM25 使用配对英文原句。 |
| `data/retrieval/stage_03_2_smoke_verification.json` | 22 条烟测逐题记录 | 无 / Top-5、原题／英文／拆分／过滤 / 不适用 / K | Retrieval-only，有运行总耗时。 |
| `evaluation/runs/stage05_cross_probe.json` | 0 个问题、1 个真实种子、1 次受控扩展 | 无 / 直接快照扩展 / 不适用 / K | Retrieval-only；0 次 Retriever 和 LLM，单步扩展耗时，非 Agent 节点计量。 |
| `evaluation/runs/stage05_ragas_smoke.json`、`stage05_ragas_smoke_configured.json` | 各 1 条相同的非法律烟测 | Judge Q + `qwen3-embedding:0.6b` / 构造上下文 / 有指标实现哈希，未冻结完整 Judge Prompt / 无法律快照 | Incompatible；两份均有 Judge input/output 和总耗时。 |
| `evaluation/runs/retriever_round1/` 下 `expansions.json` 与 `measured/{cases.json,failures.json,summary.csv,manifest.json}` | 第一轮消融，manifest 记 188 条 case | 实测检索不启 Agent LLM / Atomic 多条件、预存扩展 / 清单有 Prompt 与扩展来源指纹 / K | Retrieval-only，保留各阶段排名和计时。 |
| `evaluation/runs/rag_stage06/` 下 `baseline.jsonl`、`cases.jsonl`、`controls.jsonl`、`merge.jsonl`、`ranking.jsonl`、`retrieval.jsonl`、`structure.jsonl`、`verification/baseline.jsonl` | 13 题、26 轨；主目录逐文件分别 26、26、221、130、363、585、156 条记录 | 无新 LLM / 冻结排名、固定查询和检索对照 / 输入及代码哈希见 manifest / 历史 K，实验语料 `3431c22d19ed5bf7427641b678d1abb3ad5ae168d51806ee3397ea2ef829a003` | Retrieval-only。部分文件存阶段耗时，附 `summary.json`、`report.md`、`manifest.json` 和消融汇总。 |
| `evaluation/runs/external_rag_benchmark/` 下 `cases.jsonl`、`retrieval_traces.jsonl`、`summary.json`、`manifest.json`、`reproduction/*_hits.jsonl` | ReguLens、Aghasalim、YiYang. 共同集 13 题、26 轨，汇编逐题文件各 1222 行 | 检索结果汇编 / 原生、同预算和桥接配置与权重见 manifest / 继承历史指纹 / ReguLens 路径 K，外部语料各自固定 | Retrieval-only。部分来源有总耗时，外部生成原始文件在 manifest 中仅列路径。 |
| `data/retrieval/regulens_eu_ai_act/`、`regulens_eu_ai_act_structural/` 各 `manifest.json` 与 `bm25-*.json`、`data/retrieval/stage08-qdrant/server.{log,err}` | 索引、指纹与服务日志，0 题 | 无 / 索引各自清单 / 不适用 / 活动索引 K | Incompatible，索引支持文件。 |
| `evaluation/runs/stage11/verification/{atomic_index.json,structural_index.json,bm25_example.json,qdrant.json,stage01_validation.log,tests.log}`，以及 Stage 08–10 构建、索引校验及测试日志 | 索引／环境／运行验证和一条 BM25 示例 | 无 / 验证清单 / 不适用 / K 适用于冻结索引检查 | Incompatible；其中 BM25 示例可作单条 Retrieval-only 诊断。 |

[实验历程](../experiments.md) · [Stage 06 原始报告](../../evaluation/runs/rag_stage06/report.md) · [Stage 07 原始报告](../../evaluation/runs/external_rag_benchmark/report.md)

## 4. Gold Dataset 校验与人工标注

`--validate` 通过，数据为 `1.0.0-draft.2`，SHA-256 为 `8ad61500cac70bef9ad81ce311d4a2b8906edf350623a1e46822a10d31ef8b59`。所有签核字段为 null。

| 划分 | 题数／题组 | 中文／英文 | 可答／不可答 | Draft／已签核 |
| --- | --- | --- | --- | --- |
| Dev | 21／15 | 15／6 | 19／2 | 21／0 |
| Locked Test | 25／15 | 15／10 | 21／4 | 25／0 |
| 合计 | 46／30 | 30／16 | 40／6 | 46／0 |

- **Schema。** 覆盖题 ID、语言、划分、可答性、拒答理由、目标依赖、证据组、必要主张、参考答案、时点、来源和签核。运行时会检查证据 ID、主张与目标链接、依赖拓扑，以及双语同组和必需 Chunk 跨集合泄漏。`locked_test=true` 是发布声明，当前无签名、固定测试题成员/内容的跨发行版校验或访问控制；`upstream_sha256` 只逐项校验提供的键，未强制两个键都齐备。
- **Evidence Groups。** 54 个 required、5 个 auxiliary，共 59 个组，每组恰为一条、一个 Chunk 的路径。结构可承载多个充分证据替代路径，当前数据未纳入这类标注。应人审套用坐标过宽或替代证据可接受的情况，例如 `s02-zh` 的主张是否允许序言仅支持一般日期。
- **Required Claims。** 50 条主张、21 Dev / 29 Test；可答题均有必要主张与证据组，不可答题记录拒答理由。可用于人工完整性评价，语义充分性仍待签核。例如 `s21-zh` 把记录评估及登记合成一条，`x18-zh` 在同一主张包含一般规则和金融服务限定。若将来需要区分部分完成，先在 Dev 审核评分规则及主张粒度。
- **Source Evidence。** 59 条逐题证据记录涉及 31 个不同 Chunk，均通过活动快照的 CELEX、版本、URL、XML 定位、结构路径和官方摘录子串校验，指向冻结 EUR-Lex 英文整合文本。本次使用本地快照及现有 FORMEX 出处进行追溯，未在线重新获取法规。
- **签核可用性。** `Draft → Human Verified` 要求非空 reviewer/date，`Adjudicated` 还要求不同的 independent_reviewer 和 adjudication。字段存在且门禁可执行；日期目前仅查非空，缺结构化争议记录和签核真实性核验。当前发行版没有正式签核。

建议执行流程：

1. 独立标注者先读题、时点和官方原文，核对可答性、主体、条件、例外、日期、证据组及参考答案；盲于 Agent 和 Judge 输出。用 Dev 优先审复合主张、适用日期、罚则及拒答案例。
2. 第二标注者独立审阅高风险或有争议的 Dev 条目。保留双方理由及仲裁记录，由获授权的审核者签核。将签核结果发布至新版本 JSONL 和同名 manifest，保留原文件和冻结 Test 标签。用 `--validate` 复核新发行版和原始冻结标识。
3. 将实际答案复核另存为 `RunReviews`。用历史 observations SHA-256 绑定，按题填 `objective_matches`、覆盖检查点、引文对和主张标签，记录理由及坏例。对拒答分别审核缺失信息、证据说明和无依据陈述。
4. 在开锁或运行正式 Test 前预注册配置、指标分母、阈值及纠纷处理流程。以 Dev 做迭代，历史已曝光的题目按 Stage 05 协议披露。正式 Test 的 Gold 标签继续冻结。

[数据与清单](../../evaluation/datasets/agent_quality_v1.manifest.json) · [Schema](../../evaluation/datasets/agent_quality_v1.schema.json) · [签核协议](../evaluations/stage_05_protocol.md)

## 5. 历史回放实测

优先复用了 `evaluation/runs/stage05_dev_smoke/observations.json`（SHA-256 `8755a1afd6b94a3e9c7fec281d4a8602ca08932a5d07e191955ad1921ac7b98b`）。指定以下五条 Dev ID，运行 `--capture-draft --replay`，退出码 0。逐题 JSON 与输入完全一致，快照身份及 case digest 5/5 一致，正式指标输出 0 项。Agent 用量合计 56 次 LLM、7 次 Retriever，56 次模型调用均有 input/output。本次回放无 Agent、Retriever 或 Judge 调用。

| Dev ID | Answer / Claims / 引用对 | 生成证据 Chunk | 执行节点（有耗时） | 历史 input / output token |
| --- | --- | ---: | ---: | ---: |
| `s02-zh` | answered / 5 / 5 | 2 | 11 / 11 | 18,246 / 2,653 |
| `s21-zh` | answered / 2 / 2 | 2 | 9 / 9 | 8,792 / 1,456 |
| `m11-en` | answered / 3 / 5 | 2 | 13 / 13 | 15,667 / 2,027 |
| `x18-zh` | answered / 1 / 1 | 2 | 9 / 9 | 4,966 / 787 |
| `u03-zh` | answered / 1 / 1 | 1 | 9 / 9 | 4,935 / 853 |

复现时使用不存在的输出子目录。此命令走 Draft 通道。

```powershell
$py = 'G:/AI/envs/regulens/python.exe'
$env:PYTHONPATH = 'src'
$out = Join-Path ([IO.Path]::GetTempPath()) ('regulens-replay-' + [guid]::NewGuid())
& $py -X utf8 -m evaluation.run --replay evaluation/runs/stage05_dev_smoke/observations.json `
  --split dev --capture-draft --id s02-zh --id s21-zh --id m11-en --id x18-zh --id u03-zh --output $out
```

- **阶段和数据门禁。** 其他六份 Stage 05 observations 都通过原阶段 Draft 回放。去掉 `--capture-draft` 的五题正式回放按预期被拒绝；未指定 ID 时默认选全部 21 条 Dev，因缺 16 条观察拒绝；Draft Test 被拒绝；向 Top-1 请求 generation 被拒绝。
- **完整性边界。** 五份状态均含当前 AgentState 的必需字段，后来新增的可选 `target_planning`、`evidence_selection` 和 `error` 无值。CLI 的 `complete` 代表采集循环结束，仍须检查逐题 `errors`、终态及模块实际字段。加载器目前缺版本化 observations schema、重复题 ID 检查、逐阶段必需字段和内容一致性校验，部分缺失会在评分时才暴露。回放比对活动知识身份；记录的 `knowledge_files_sha256` 未在回放分支逐文件重算。
- **生成输入。** 五份 `generation_context` 原样保留，且与当前 helper 从历史状态投影出的证据片段逐题一致。它取终态 merged chunks 与 supporting IDs 的交集，保存 Chunk ID 和摘录。完整请求的别名、目标、坐标、前次 verifier 反馈及逐尝试输入没有在该字段中保存；`s02-zh` 有两次生成。当前结构索引路径会先投影到 Atomic，再给生成器，评测 helper 仍在 merged hit 上取片段。应用双索引回答评分前需要校验实际输入与评测输入。
- **Annotation 绑定。** `case_sha256` 包含题、划分和语义标注，排除 `review` 与 `verification_status`，兼容旧题头 `001.001` 的档案。用内存副本验证，改动签核元数据保留摘要，改动 `reference_answer` 则改变摘要并会触发绑定拒绝。未编辑或重新发行任何 Gold 文件。签核后若有语义修订，保留原 observations，后续通过独立且显式的重绑协议审批。
- **人审绑定。** `--reviews` 要求正式 replay 并校验精确源文件 SHA-256 与题 ID。七份回放均为 Draft，正式人审联测待合法签核和独立标签。当前回放会重写外层发行版元数据，原始逐题 `expected` 仍是旧采集时的快照，解释结果时应保留两者。
- **自动校验。** `python -m unittest discover -s tests -v` 运行 84 项，83 通过，1 项可选 Snowball stemmer 跳过。

## 6. Answer Evaluation 的主要问题

- 五条历史答案有 14 个主张–引用关系，确定性复核全部存在且六项坐标、版本、原文检查通过。同一批次仍可见法律或答题范围风险：`m11-en` 的义务主体和罚则与 Draft 所指路径错位；`u03-zh` 终态为 answered，但正文讨论费用承担而未交代具体收费是否可确定；`x18-zh` 给出期限，部分适用限定值得复核；`s02-zh` 的一般日期和额外例外应分别审核。以上为历史坏例线索与 Draft 对照，等待独立法条核查。 [逐题观察](../../evaluation/runs/stage05_dev_smoke/observations.json) · [历史坏例](../evaluations/stage_05_report.md)
- 当前 `answer_scores` 要求覆盖全部已发布结构化主张和引用对，尚无主张严重性、部分符合、答案措辞层独立相关性、含糊或有条件作答的量表。人工标注的法律正确、引用组合支持、生成忠实度须分别判断。拒答的终态评分和内容评分已分开，建议再明确可答题拒答记入整体成功率的规则，避免只对实际作答的题报告表现。
- 收集与诊断仍沿用 Stage 05 的检索假设。`settings.py` 缺 structural、目标规划、恢复开关及物理索引等归因信息；检索排名指标以 Atomic Chunk ID 评分，双索引结果需先用明确的映射口径核对。现有配置可继续用于原历史回放。

## 7. Judge 可靠性与人审一致性

| Judge 指标 | 现有输入与边界 |
| --- | --- |
| Faithfulness | answered 状态、最终回答和 `generation_context` 英文证据片段，衡量上下文支持。法律正确性由独立人审官方法源与适用条件。 |
| Answer Relevancy | answered 状态、问题和最终回答，依赖 Judge 生成的反问和嵌入。须检查中文回答与英文问题的语言差异及部分答题。 |
| Context Precision | 最终 merged chunk 正文、问题及 `reference_answer`；按序评价相关上下文，对冻结参考答案质量敏感。 |
| Context Recall | 同上，以参考答案陈述能否在候选中找到支持为依据；与确定性 Gold 证据组 Recall 保持独立。 |

`RagasJudge` 有独立 provider、端点、模型、嵌入配置，允许与 Agent 使用不同模型。代码仅比较模型 ID，匹配时标记 Self-evaluation，模型别名、版本和供应方差异未做身份校验。两份历史联测实际仍是与 Agent 同标签的 `qwen3:4b`，独立配置的是嵌入。首次 Faithfulness 和 Context Recall 输出截断；配置 4096 输出 token、`reasoning_effort=none` 后四项均为有限值。历史复验 JSON 的总 `availability` 仍写失败或不适用，应以逐指标值理解历史结果，现版改为任一指标返回有限值即 scored。当前缺逐指标成功率汇总；评分只给可答题派发 Judge，跳过不可答的内容诊断。 [Judge 实现](../../evaluation/ragas_eval.py) · [烟测](../../evaluation/runs/stage05_ragas_smoke.json) · [配置复验](../../evaluation/runs/stage05_ragas_smoke_configured.json)

现有实现支持 Faithfulness 同题对照，导出 `abs(Judge − Human)` 及 `Judge − Human`，可汇总 MAE 和有符号偏差。目前没有已签核配对样本。推荐预先记录独立模型版本、接入配置、嵌入版本、Prompt／指标实现指纹及有效响应率，再开展 Dev 人审校准：

1. 两名审核者盲评同一冻结输出，分别记录法律正确、完整性、忠实度、相关性、上下文排名相关性及参考答案事实支持。以同一内容和共同判定单位进行比较。Faithfulness 优先对齐陈述和发布主张，无法对齐时只计算逐题分数差并注明粒度。
2. 逐指标记录有效配对数、覆盖率和缺失原因。连续分数报 MAE、平均有符号偏差及 Spearman 相关；可复核的二元标签报混淆矩阵和 Cohen’s κ，有序量表使用加权 κ。先报告人–人的一致性，再用仲裁标签评估 Judge–人一致性。按题组做 bootstrap 区间，避免把双语轨当独立样本。
3. 对 Dev 预先定义等价证据、严重错误及决策阈值，单独抽检看似忠实却引用错主体、缺例外或误答不可答的案例。五条历史答案可做定性校准首批样本，待有更大且覆盖不同题型的配对集后再估计可靠性。法律正确性单独汇报。

## 8. Stage 12.2 实施顺序与具体文件

| 顺序 | 文件 | 建议的最小修改与验收 |
| --- | --- | --- |
| 1. 先落实离线评审 | `evaluation/run.py`、`evaluation/settings.py`、`tests/test_evaluation.py` | 对 replay 增加显式关闭 Judge、分阶段观察校验、重复 ID 检查和易读拒绝原因。保留旧信封兼容并补齐源运行与评分发行版的不同指纹。用现有五题回归覆盖正例、缺阶段、快照与 digest 失配；金标语义修订走显式授权的重绑，绝不回写历史。 |
| 2. 完成独立 Dev 签核 | `evaluation/dataset.py`、`evaluation/reviews.py`、`docs/evaluations/stage_05_protocol.md` | 固定划分成员和冻结标签指纹，补严签核与上游清单校验，给人工答案相关性、复杂限定和拒答配对增加记录规范。以独立签核文件和独立 run review 验证正式无 Judge 回放。 |
| 3. 确认评分输入与新配置 | `evaluation/run.py`、`evaluation/settings.py`、`evaluation/diagnostics.py`、`evaluation/metrics.py`、`evaluation/scoring.py` | 复用实际生成证据选择及 Atomic 映射，捕获逐次生成证据和上下文来源。若评测层现有接口只提供投影，输出投影类型和可核验范围。保存运行开关与索引指纹；用已观察候选而非旧合并规则估计新配置的纠错增量。 |
| 4. 加齐可观测效率 | `evaluation/run.py`、`evaluation/report.py` | 补逐题 input/output、LLM/Retriever calls、P50/P95、按节点聚合和分类型 retry rate，报告计量覆盖率并分开采集耗时、回放耗时与 Judge 开销。 |
| 5. 通过 Dev 校准后再正式评价 | `evaluation/ragas_eval.py`、`evaluation/scoring.py`、`evaluation/report.py` | 补 Judge 模型可追溯身份、逐指标可用率、盲评配对与错误明细。在协议内登记独立 Judge 配置和验收阈值；合法批准新采集后对 Dev 验证当前 Agent 完整回答。正式 Test 留待预注册配置和签核发行版就绪。 |

复用 Stage 05 的 Dataset、观察文件、人工 Review、计分与报告接口。Stage 12.2 首个验收用历史五题跑通「经签核的 Dev 发行版 + 独立人审 + 原回答离线回放」，并报告哪些语义修订导致旧 digest 失配。Stage 10 冻结首轮检索继续提供证据覆盖基线。
