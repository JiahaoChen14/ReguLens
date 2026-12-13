# Stage 09 双语目标查询规划

> **Historical** · 新评测遵循 [Evaluation Framework V2](../evaluations/README.md)。

双语策略将 Candidate 完整召回从 **21/26 提高到 24/26**，最终完整召回从 **14/26 提高到 15/26**。四条重点轨均达到最终完整召回。另有 6 条原本完整的轨在 Final@10 退步，平均最终 Chunk Recall 从 75.64% 降至 72.44%，所以本阶段将双语策略保留为显式开启选项，默认继续使用 `legacy`。

| 阶段 | FullRecall · A → B | Chunk Recall · A → B | MRR · A → B | nDCG · A → B |
| --- | --- | --- | --- | --- |
| Candidate@100 | 21/26 → 24/26 | 91.41% → 96.79% | 0.5275 → 0.5437 | 0.3510 → 0.3808 |
| Reranker@20 | 18/26 → 19/26 | 84.62% → 83.33% | 0.5526 → 0.5709 | 0.3656 → 0.3956 |
| Final@10 | 14/26 → 15/26 | 75.64% → 72.44% | 0.5526 → 0.5660 | 0.3474 → 0.3735 |

Chunk Recall、MRR 和 nDCG 均按语言轨宏平均。相关性和覆盖按已有原子证据映射计算。A 的 26 条逐轨指标、证据排名和各目标 CE 排名均与 Stage 08 实测一致。B 有 25 条有效目标计划，x77/zh 因产生题面未给出的数值触发 Global CE，最终仍完整。

## 查询规划与接入

| 环节 | A · Stage 08 实测入口 | B · 双语目标规划 |
| --- | --- | --- |
| 目标来源 | 生产 Retriever 从原题标点、疑问词和日期句式提取显式目标 | Agent 复用现有结构化模型接口，只传原题和原始语言。根据题面显式表达补全独立的禁止范围、适用日期和算力阈值 |
| 目标记录 | 切分的原文片段及实际 Dense、BM25、CE 输入 | `target_id`、`target_description`、`original_language`、`original_query`、`corpus_language_query`、`target_type` |
| Dense / BM25 | 原题和切分片段均按原语言检索 | 初次检索中两个通道均用英文目标表达。中文目标保留在记录中 |
| Cross-Encoder | 有目标时使用原语言的目标片段。无目标时使用原题 | 有有效计划时使用独立英文目标查询。生成失败、无目标或重复计划校验失败时，使用原题执行 Global CE |
| 合并 | 候选池及目标排序均轮转 | 沿用同一轮转和证据去重规则，CE 分数只在同一目标内使用 |

Stage 08 实测使用 Retriever 的问题拆分规则。Stage 08 Agent 的在线路径本身已有 LLM 分解和英文扩写，初始 Dense 通常使用子问题和原题拼接，BM25 使用模型扩写，CE 使用子问题文本。两条入口的 Global 回退条件应分别理解。实测 m03/zh 的原题只有一个末尾问号，阈值藏在陈述句里，因此规则返回空目标并触发 Global CE。m12 原计划只拆出日期和处罚，x71/zh 的两个目标是行为描述和含行为描述的中文原题。两者都未形成适合英文检索的独立日期表达。原始目标和各索引完整排序见 [Stage 08 轨迹](../../evaluation/runs/stage08/measured/retrieval_traces.jsonl)。

双语模式沿用 Agent 的理解、计划、检索、证据审核和引用流程。本地结构化模型使用 Stage 04 已配置的 `qwen3:4b`。原题中的条款号、数量和语言均校验，格式或语义校验失败时重试一次。题面补全使用通用法律事实类型和明示条件，查询不接触评测答案、必要证据列表或证据 ID。

两臂使用同一固定知识快照、1,135 条 Atomic 和 920 条 Structural，均用现有 BGE-M3、原版 BM25、RRF 60、BGE-Reranker-v2-m3、Candidate@100、CE 前 20 的评测窗口及 Final@10 / 4096 正文 token。A 通过同一个 Retriever 重跑。复用 Stage 07 的评分函数与冻结标注。基线名次全部来自 RRF 60 的本次运行。

## 完整数据

### 26 条语言轨

每个召回格为命中的必要证据数，左侧为 A，右侧为 B。命中数达到分母时该轨 FullRecall 为 1。表末为 Final@10 的排序指标，三个阶段逐轨的四项精确指标均在下方逐轨文件。

| 轨道 | Candidate@100 | Reranker@20 | Final@10 | Final MRR | Final nDCG |
| --- | --- | --- | --- | --- | --- |
| m01/en | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 | 0.500 → 1.000 | 0.414 → 0.637 |
| m01/zh | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 1/2 | 0.500 → 0.200 | 0.441 → 0.151 |
| m03/en | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 | 0.500 → 0.500 | 0.441 → 0.441 |
| m03/zh | 2/2 → 2/2 | 1/2 → 2/2 | 1/2 → 2/2 | 1.000 → 0.500 | 0.390 → 0.441 |
| m05/en | 2/2 → 2/2 | 2/2 → 2/2 | 1/2 → 1/2 | 0.200 → 1.000 | 0.151 → 0.390 |
| m05/zh | 2/2 → 2/2 | 2/2 → 1/2 | 1/2 → 1/2 | 0.333 → 0.100 | 0.195 → 0.113 |
| m06/en | 2/3 → 3/3 | 1/3 → 1/3 | 1/3 → 0/3 | 0.333 → 0.000 | 0.151 → 0.000 |
| m06/zh | 3/3 → 2/3 | 2/3 → 1/3 | 1/3 → 1/3 | 0.333 → 0.500 | 0.151 → 0.191 |
| m11/en | 2/2 → 2/2 | 2/2 → 1/2 | 2/2 → 0/2 | 0.250 → 0.000 | 0.286 → 0.000 |
| m11/zh | 2/2 → 2/2 | 2/2 → 0/2 | 2/2 → 0/2 | 0.500 → 0.000 | 0.397 → 0.000 |
| m12/en | 5/5 → 5/5 | 3/5 → 5/5 | 3/5 → 5/5 | 0.500 → 1.000 | 0.340 → 0.602 |
| m12/zh | 3/5 → 5/5 | 2/5 → 5/5 | 2/5 → 5/5 | 1.000 → 1.000 | 0.319 → 0.602 |
| m13/en | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 | 1.000 → 1.000 | 0.637 → 0.637 |
| m13/zh | 2/2 → 2/2 | 2/2 → 2/2 | 1/2 → 2/2 | 0.333 → 1.000 | 0.195 → 0.637 |
| a04/en | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 | 1.000 → 1.000 | 0.541 → 0.637 |
| a04/zh | 1/2 → 2/2 | 1/2 → 2/2 | 1/2 → 2/2 | 1.000 → 1.000 | 0.390 → 0.637 |
| a11/en | 1/2 → 2/2 | 1/2 → 2/2 | 1/2 → 2/2 | 0.500 → 0.500 | 0.246 → 0.441 |
| a11/zh | 2/2 → 1/2 | 2/2 → 1/2 | 2/2 → 1/2 | 0.500 → 0.500 | 0.369 → 0.246 |
| x71/en | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 | 1.000 → 1.000 | 0.559 → 0.637 |
| x71/zh | 1/2 → 2/2 | 1/2 → 2/2 | 1/2 → 2/2 | 0.333 → 0.500 | 0.195 → 0.441 |
| x74/en | 2/2 → 2/2 | 2/2 → 2/2 | 1/2 → 1/2 | 0.500 → 0.250 | 0.246 → 0.168 |
| x74/zh | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 1/2 | 0.250 → 0.333 | 0.291 → 0.195 |
| x76/en | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 | 0.500 → 0.333 | 0.414 → 0.363 |
| x76/zh | 2/2 → 2/2 | 2/2 → 1/2 | 2/2 → 1/2 | 0.500 → 0.500 | 0.385 → 0.246 |
| x77/en | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 | 0.500 → 0.500 | 0.441 → 0.414 |
| x77/zh | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 | 0.500 → 0.500 | 0.441 → 0.441 |

### 四条重点轨的逐证据排名

CE 全榜为目标局部排序轮转后的完整名次。前 20 列用于验收。破折号表示该证据在相应窗口中缺失。各目标列列出证据在每个独立 CE 排名中的位置，顺序与该轨的查询表相同。

| 轨道 | 必要证据 | Candidate A → B | CE 全榜 A → B | CE@20 A → B | Final@10 A → B | 目标 CE A → B |
| --- | --- | --- | --- | --- | --- | --- |
| m12/en | Article 113 第 3 子段 | 4 → 2 | 5 → 2 | 5 → 2 | 5 → 2 | 3/48 → 32/1/31 |
| m12/en | Article 5(1) 引导语 | 10 → 1 | 4 → 1 | 4 → 1 | 4 → 1 | 8/2 → 1/4/3 |
| m12/en | Article 5(1)(ba) | 64 → 5 | 22 → 1 | — → 1 | — → 1 | 24/13 → 1/4/5 |
| m12/en | Article 5(1)(bb) | 42 → 5 | 36 → 1 | — → 1 | — → 1 | 29/33 → 1/4/5 |
| m12/en | Article 99(3) | 6 → 17 | 2 → 3 | 2 → 3 | 2 → 3 | 30/1 → 16/17/1 |
| m12/zh | Article 113 第 3 子段 | 7 → 2 | 1 → 2 | 1 → 2 | 1 → 2 | 1/18 → 31/1/61 |
| m12/zh | Article 5(1) 引导语 | 91 → 1 | 31 → 1 | — → 1 | — → 1 | 21/19 → 1/4/4 |
| m12/zh | Article 5(1)(ba) | — → 5 | — → 1 | — → 1 | — → 1 | —/— → 1/4/5 |
| m12/zh | Article 5(1)(bb) | — → 5 | — → 1 | — → 1 | — → 1 | —/— → 1/4/5 |
| m12/zh | Article 99(3) | 20 → 17 | 6 → 3 | 6 → 3 | 6 → 3 | 30/3 → 16/16/1 |
| x71/zh | Article 113 第 3 子段 | — → 2 | — → 2 | — → 2 | — → 2 | —/— → 52/1 |
| x71/zh | Article 5(1)(bb) | 4 → 11 | 3 → 3 | 3 → 3 | 3 → 3 | 2/2 → 2/4 |
| m03/zh | Article 51(2) | 46 → 1 | 38 → 3 | — → 3 | — → 3 | 38 → 2/77 |
| m03/zh | Article 53(2) | 1 → 2 | 1 → 2 | 1 → 2 | 1 → 2 | 1 → 24/1 |

| 轨道 | A 的 CE 目标 | B 的 CE 目标 |
| --- | --- | --- |
| m12/en | q1 · The prohibitions in Article 5 became applicable before the rest of the Regulation. From when<br>q2 · The prohibitions in Article 5 became applicable before the rest of the Regulation. what is the penalty for breaching them | q1 · Article 5 prohibited AI practices list of practices prohibited<br>q2 · entry into force and application dates Chapter on prohibited AI practices shall apply<br>q3 · penalty for breaching prohibitions in article 5 of regulation eu 2024 1689 what is the penalty for breaching them |
| m12/zh | q1 · 第 5 条的禁令早于该条例其余规定开始适用。 它们自何时起适用<br>q2 · 第 5 条的禁令早于该条例其余规定开始适用。 违反禁令会受到什么处罚 | q1 · Article 5 prohibited AI practices list of practices prohibited<br>q2 · entry into force and application dates Chapter on prohibited AI practices shall apply<br>q3 · sanctions for violating prohibitions in Article 5 of Regulation (EU) 2024/1689 |
| x71/zh | q1 · 对生成儿童性虐待材料的 AI 系统的禁令<br>q2 · 对生成儿童性虐待材料的 AI 系统的禁令，自何时起适用？ | q1 · prohibition on generating child sexual abuse material systems in AI models under Regulation (EU) 2024/1689<br>q2 · entry into force and application dates Chapter on prohibited AI practices shall apply |
| m03/zh | global · 某通用 AI 模型用 10^26 次浮点运算完成训练，并以自由及开源许可证发布。第 53 条第 2 款的开源豁免是否免除其提供者的技术文档义务？ | q1 · general-purpose AI model systemic risk presumption cumulative amount of computation used for training 10^26 floating point operations<br>q2 · scope of documentation exemption under open-source license in Article 53(2) of the EU AI Act |

- **m12/en 和 m12/zh**。禁令范围、开始适用日期和违反禁令的制裁分别使用独立查询。两轨都通过候选第 5 的结构证据覆盖 (ba) 和 (bb)，该证据经范围目标排序后合并在第 1，最终也在第 1。英文两项从 CE 22、36 提至第 1，中文两项从候选缺失变为最终命中。
- **x71/zh**。日期查询使用法规生效和适用时间的英文术语。对应子段从候选缺失变为 Candidate、CE、Final 均第 2。行为本身保留独立禁止目标，最终第 3。
- **m03/zh**。独立算力推定查询保留 `10^26` 和浮点运算单位。Article 51(2) 从候选第 46、Global CE 第 38 进到候选第 1、合并 CE 第 3、最终第 3。豁免查询保留原题给出的 Article 53(2)，最终第 2。

### 其余语言轨及未解决案例

其余 22 轨中，m13/zh、a04/zh、a11/en 恢复最终完整召回，m01/zh、m11/en、m11/zh、a11/zh、x74/zh 和 x76/zh 从完整变为不完整。m06/en 在候选池多命中一项，最终从 1/3 降为 0/3。m06/zh 最终仍为 1/3。下表列出 B 所有未交付的必要证据及各自首次缺失阶段。

| 轨道 | 候选首次缺失 | CE 前 20 首次缺失 | 最终选择首次缺失 |
| --- | --- | --- | --- |
| m01/zh | — | — | Article 50(3) |
| m05/en | — | — | Annex III(1) |
| m05/zh | — | Annex III(1) | — |
| m06/en | — | Article 99(4)、Article 6(2) | Annex III(4) |
| m06/zh | Article 6(2) | Annex III(4) | — |
| m11/en | — | Article 99(4) | Article 50(1) |
| m11/zh | — | Article 99(4)、Article 50(1) | — |
| a11/zh | Article 113 第 3 子段 | — | — |
| x74/en | — | — | Article 52(1) |
| x74/zh | — | — | Article 52(1) |
| x76/zh | — | Annex III(4) | — |

B 仍有 16 次必要证据缺失。候选、CE 前 20 和最终选择首次缺失分别为 2、8、6 次。

- [模型目标、原题和原始结构化响应](../../evaluation/runs/stage09/ab/plans.jsonl) 和 [规划清单](../../evaluation/runs/stage09/ab/planner.json)。
- [两臂 52 条检索轨迹](../../evaluation/runs/stage09/ab/retrieval_traces.jsonl) 记录实际目标、通道查询和命中、索引内 RRF、共享候选、各目标 CE 全量排序及最终证据。每条命中保留原始 Dense 和 BM25 名次和分数。
- [两臂逐轨指标、逐证据排名和首次缺失阶段](../../evaluation/runs/stage09/ab/cases.jsonl)、[汇总](../../evaluation/runs/stage09/ab/summary.json) 和 [实验清单](../../evaluation/runs/stage09/ab/manifest.json)。

## 配置、复现和回滚

从仓库根目录运行，使用现有本机 Ollama、Qdrant 和 CUDA 模型。输出目录须为新的运行目录。

```powershell
$py = 'G:/AI/envs/regulens/python.exe'
$env:OLLAMA_MODEL = 'qwen3:4b'
$out = 'evaluation/runs/stage09/recheck'
& $py -X utf8 scripts/evaluate_stage09.py --provider ollama --output $out
& $py -X utf8 scripts/evaluate_stage09.py --plans "$out/plans.jsonl" --output $out
& $py -X utf8 -m unittest discover -s tests -v
```

复算已冻结的计划时，将 `--plans` 指向 `evaluation/runs/stage09/ab/plans.jsonl`。生产默认 `structural.enabled = false`。双语规划独立配置为 `target_planner.mode = "bilingual"`，可通过环境变量启用，也可按以下命令回滚。

```powershell
$env:REGULENS_TARGET_PLANNER = 'bilingual'
& $py -X utf8 scripts/run_agent.py --provider ollama '聊天机器人提供者必须向用户披露什么？未履行义务时适用什么罚款？'
$env:REGULENS_TARGET_PLANNER = 'legacy'
```

## 代码和测试

- 目标数据结构、问题侧补全和校验在 `src/regulens/retrieval_targets.py`，新提示词在 `src/regulens/agent_prompts/bilingual_targets.txt`。
- Agent 接入和轨迹在 `src/regulens/agent.py`、`src/regulens/agent_schema.py`，配置在 `src/regulens/retrieval_config.py`、`config/retrieval.toml`，候选与目标查询路由在 `src/regulens/retrieval.py`、`src/regulens/dual_retrieval.py`。
- 增加冻结 A/B 入口 `scripts/evaluate_stage09.py` 和回归测试 `tests/test_bilingual_targets.py`。共运行 82 项，81 项通过，Stage 06 可选 Snowball 词干测试跳过。见 [测试日志](../../evaluation/runs/stage09/tests.log)。

关闭结构索引后，使用真实 Agent `C` 策略对 m03/zh 做检索冒烟验证。成功生成两个英文 CE 目标，Atomic Index 返回 100 个候选，最终交付 10 个块。
