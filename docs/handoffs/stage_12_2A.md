# ReguLens Stage 12.2A · 评测基础设施

> **Active（采集契约）** · 新评测遵循 [Evaluation Framework V2](../evaluations/README.md)。

本阶段在 Stage 05 的采集、回放、人工复核和报告入口上扩展了生成证据与效率计量。新采集的完整 Agent 评测默认使用 Stage 10 C，历史回放默认离线。生产入口继续使用其现有配置。 [Stage 05 协议](stage_05.md) · [Stage 10 配置](stage_10.md) · [Stage 12.1 审计](stage_12_1.md)

## 修改文件与复用

| 文件 | 交付 |
| --- | --- |
| `evaluation/run.py`、`settings.py` | 沿用 Stage 05 CLI、逐题采集和运行清单。增加 `--no-judge`、`--judge`、`--profile`、`--rebind`、原始与评分发行版标识、索引和模型指纹、独立 Agent 墙钟计时。 |
| `evaluation/dataset.py`、`replay.py` | 复用 Stage 05 Pydantic Dataset、快照身份和历史语义摘要规范。增加逐阶段观察校验、重复 ID 检查及 Dev 重绑授权。 |
| `src/regulens/agent.py`、`agent_model.py` | 从生成调用边界记录实际请求、原证据与选择信息。从已有调用记录补充 Schema retry、Retriever 调用与缓存计量，以及兼容端点提供的 prompt cache token。 |
| `evaluation/generation.py`、`diagnostics.py`、`metrics.py`、`scoring.py` | 复用 Stage 05 证据组、引文、拒答和人工评分。新增逐次生成证据、上下文变化、Structural 排名到 Atomic Gold 的映射及实际纠错候选。 |
| `evaluation/efficiency.py`、`report.py` | 扩展原 JSON、CSV、Markdown 报告，提供逐题与分组效率、节点汇总、分母、覆盖率和 Judge 可用率。 |
| `evaluation/ragas_eval.py` | 沿用 Ragas Collections 和独立部署配置，补齐身份、Prompt、运行参数、用量及逐指标失败类型。 |
| `tests/test_evaluation.py`、`tests/test_structural_retrieval.py` | 增加历史回放、拒绝条件、重绑、Stage 10 C 生成请求、效率及 Judge 回归测试。 |

## 历史 Replay 验收

`--replay` 默认离线，`--no-judge` 可显式固定该行为。完整性检查包括信封、选中的阶段字段、题 ID、快照与已记录的知识文件哈希、逐题 Gold semantic digest。缺失和不匹配错误含题或阶段定位。旧 Stage 05 信封按 v1 读取，兼容 case 题头短版本。每次复评导出到新的目录，逐题观察保留原对象。

实测读取 `stage05_dev_smoke`，源 observations SHA-256 为 `8755a1afd6b94a3e9c7fec281d4a8602ca08932a5d07e191955ad1921ac7b98b`。原始发行版为 `1.0.0-draft.1`，当前评分发行版为 `1.0.0-draft.2`。五题完整回放退出码为 0，导出的五份逐题记录与源 JSON 逐对象相等。新增 Agent、Retriever、Judge 调用均为 0。当前发行版仍全为 Draft，这次实际 CLI 运行保留草稿通道，正式质量分数为 0 项。回归测试另外用内存中的签核标记覆盖正式离线评分分支及确定性引文评分。 [回放汇总](../../evaluation/runs/stage12_2a_dev_replay_final/summary.md) · [机器可读结果](../../evaluation/runs/stage12_2a_dev_replay_final/results.json)

| Dev ID | 历史终态 | 主张 / 引用对 | 历史生成上下文块 / 尝试 | Input / Output token |
| --- | --- | ---: | ---: | ---: |
| `s02-zh` | answered | 5 / 5 | 2 / 2 | 18,246 / 2,653 |
| `s21-zh` | answered | 2 / 2 | 2 / 1 | 8,792 / 1,456 |
| `m11-en` | answered | 3 / 5 | 2 / 1 | 15,667 / 2,027 |
| `x18-zh` | answered | 1 / 1 | 2 / 1 | 4,966 / 787 |
| `u03-zh` | answered | 1 / 1 | 1 / 1 | 4,935 / 853 |

其余六份本地 Stage 05 observations 均通过各自原采集阶段的加载校验。Stage 10 冻结清单中的九份运行清单、输入和输出均匹配既有 SHA-256。当前 Gold 的 `--validate` 确认 21 Dev、25 Locked Test，全部 Draft。

```powershell
$py = 'G:/AI/envs/regulens/python.exe'
$env:PYTHONPATH = 'src'
$out = Join-Path ([IO.Path]::GetTempPath()) ('regulens-stage12-2a-' + [guid]::NewGuid())
& $py -X utf8 -m evaluation.run --replay evaluation/runs/stage05_dev_smoke/observations.json `
  --split dev --capture-draft --no-judge --id s02-zh --id s21-zh --id m11-en --id x18-zh --id u03-zh --output $out
```

Gold 语义变更默认拒绝。经批准的 Dev 重绑通过 `--rebind <authorization.json>` 绑定当前源 observations 的 SHA-256、评分 Dataset SHA-256 和每题旧／新 semantic digest。授权文件包含 `source_observations_sha256`、`scoring_dataset_sha256`、`authorized_by` 和以题 ID 为键的 `cases`。每题记录 `original_case_sha256`、`scoring_case_sha256`、`reason`。程序校验已有问题身份和划分，再把授权写入新运行清单。人工复核文件继续用 `--reviews` 绑定输入 observations 的精确文件 SHA-256。

## Stage 10 C 适配

- 新 Agent 采集启用 Bilingual Target Planner、Structural Index、Evidence Recovery 和目标级 CE。可用 `--profile stage10-c` 固定此评测配置。显式 `--profile configured` 或自定义 `--retrieval-config` 可用于对照，纯检索默认沿用现有配置。
- 每次生成尝试记录传给模型的 `request`，包括 Alias、证据摘录、目标、法律坐标、上次核验反馈。 `source_evidence` 记录 Alias 对应的原始 Atomic 行，`projection_inputs` 保留送入投影的检索行与 Structural 的 XML 区间，`atomic_mapping` 给出映射。 `evidence_selection`、`selected_chunk_ids`、`generation_feedback`、`verifier_feedback` 和 `context_delta` 保留选择与尝试间变化。
- `generation_context` 来自最后一次实际生成请求。新轨迹用这些片段评估 Faithfulness、Context Precision、Context Recall，正式可答题另有确定性的生成证据组覆盖。历史五题保留 `legacy_projection` 来源。Retrieval@K 以真实返回块占用名次，每个前缀展开 Atomic 覆盖。排名增益每个块用新覆盖原子的最高 Gold 等级，跨块重复的原子只贡献一次。
- 新采集的扩写、纠错和跨引用读取实际选择和映射。纠错保留每条 `correct → retrieve` 实际执行边前后的选择，以及执行边级召回差。跨多次纠错的首尾差可能同时包含中间流程变化。
- 集成测试以本地真实 Structural/Atomic 语料行和受控 Retriever、模型执行完整图。验证双语计划、恢复选择、两次生成请求的精确比对、Verifier 反馈传递和最终原子证据。冻结 Stage 10 结果的采集范围仍是首轮检索。

## Token、Calls、Latency 与 Retry

五条历史题合计 52,606 input 和 7,776 output token。题均 input **10,521.2**、output **1,555.2**、total **12,076.4**，原始 LLM 计量覆盖 **56/56** 次。原始题均 LLM **11.2** 次、Retriever **1.4** 次。 `generate` 节点 6 次访问，6/6 计时，节点均值 **5,160.1 ms**，消耗 **10,127 input / 1,870 output**。历史 Agent 墙钟覆盖 **0/5**，P50/P95 为 null。一次受控回归用 85/105 ms 的外层时钟和一条缺失样本验证了 P50 85、P95 105、覆盖 2/3。约 119 ms 的实际回放耗时记录在本次运行清单。

| 指标 | 分母和缺失口径 |
| --- | --- |
| Input / Output / Total Tokens per Question | 输出已报告部分及完整计量题两套均值。完整题要求相应字段覆盖全题 LLM 调用。Total 只纳入 input、output 都存在的调用。每项另报覆盖调用数 / 已记录 Agent LLM 调用数。 |
| LLM / Retriever Calls per Question | 按有该计数的题取均值，覆盖率相对本组题数。一次共享目标检索记一次 Retriever API 调用，另存 Agent 的逻辑目标预算计数。独立检索控制与 Judge 调用单列。 |
| Cache Hits | Retriever 用已有查询批次的复用次数。LLM 端点提供 `cached_tokens` 时记录正数请求次数及覆盖；没有该字段时返回 null，历史五题的 LLM cache 覆盖 0/56。 |
| Agent Wall Time、P50/P95 | 只取原采集的 `Agent.invoke` 墙钟样本。P50/P95 用最近秩，分母为有测量的题，覆盖率相对本组题数。节点计时按访问聚合，报告访问次数、实测次数及调用覆盖。 |
| Schema Retry Rate | 二次 Schema 调用 / 初次逻辑结构化调用。生成／核验节点重访计入生成类重试。五条历史题为 0/56。 |
| Generation Retry Rate | 尝试两次及以上的题 / 至少尝试生成一次的题。五条历史题为 1/5。 |
| Retrieval Rewrite Rate | 产生了可供检索的改写查询的题 / 到达检索的题。五条历史题为 0/5。 |
| Corrective Retrieval Trigger Rate | 进入 `correct` 节点的题 / 到达检索的题。五条历史题为 0/5。 |
| Actual Corrective Retrieval Execution Rate | 纠错后实际发起新检索的题 / 到达检索的题。五条历史题为 0/5。条件版另用进入 `correct` 的题作分母，历史为 0/0、值为 null。 |

## Judge 配置与验证

使用 Stage 05 的独立 `REGULENS_JUDGE_PROVIDER`、`REGULENS_JUDGE_BASE_URL`、`REGULENS_JUDGE_MODEL`、`REGULENS_JUDGE_EMBEDDING_MODEL` 和密钥配置。可用 `REGULENS_JUDGE_MODEL_VERSION`、`REGULENS_JUDGE_MODEL_DIGEST`、`REGULENS_JUDGE_MODEL_FAMILY` 声明模型身份。Agent 采集使用对应的 `REGULENS_AGENT_MODEL_*` 元数据变量；这三个变量用于记录身份。模型名、模型族或 artifact digest 相同的标记为 Self-evaluation。声明的模型族和 artifact digest 均可比较且均不同，才标记为已声明独立；其余标记独立性未验证。

清单包含端点身份哈希、Ragas 版本、指标实现和 Prompt 源哈希、嵌入模型及可选版本、输出预算、reasoning effort、超时和严格度。逐指标记录实际请求的 Prompt SHA-256、显式参数、成功数、尝试数、失败分类、跳过原因和未派发数。成功率分母为实际尝试，非有限分数算失败。Ragas 0.4.4 构造与元数据烟测通过，另用测试替身验证指标结果和失败汇总。线上 Judge 法律题和人审校准尚待独立样本。

## 测试结果

`python -X utf8 -m unittest discover -s tests -v` 共 **93 项，92 通过，1 跳过**。跳过项要求可选的 Snowball stemmer。验证覆盖五题全阶段回放、无模型调用、缺阶段、重复 ID、知识快照失配、Gold semantic digest 失配、显式重绑、真实生成请求记录、纠错执行与缓存复用区分、缺失 token 和独立墙钟。 [完整日志](../../evaluation/runs/stage12_2a_tests.log)

## Stage 12.2B 数据接口与待验证项

| 接口 | 用于对比与消融 |
| --- | --- |
| `observations.json` v2 | 以 `question_id` 关联原运行、原题摘要、AgentState、执行节点、每次生成输入、实际候选选择和原始墙钟。v1 继续可读。 |
| `manifest.json` | 通过 `source_dataset`、`scoring_dataset`、`source_run_sha256`、`origin_run_sha256`、配置和代码指纹锁定比较口径。记录实际使用的索引标识、预置模型身份及 Judge 配置。 |
| `results.json` | 以 `question_group_id` 配对双语题，以 `question_id`、`source_case_sha256` 和 `scoring_case_sha256` 联结轨迹与当前金标。每题有最终答案、评分、效率和 Judge 明细，分组层包含汇总及覆盖。 |
| `cases.csv`、`review_schema.json` | 前者提供快速表格核对，后者供独立人审按源轨迹关联主张、证据和裁定。 |

Stage 12.2B 仍需签核的 Dev Gold、独立人工评分、Stage 10 C 真实端点全链路样本，以及可核验的各臂模型身份。历史五题缺逐次请求和原始 Agent 墙钟，冻结 Stage 10 首轮轨迹缺最终答案。跨模型效率比较应同时报告计量覆盖和缓存口径。
