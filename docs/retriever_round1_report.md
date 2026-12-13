# ReguLens Retriever 第一轮消融

> **Historical** · 新评测遵循 [Evaluation Framework V2](evaluations/README.md)。

## 结论

- **英文多跳首选下一轮验证 R4，中文多跳以 R1 Dense 为基线。** 在 Gold 无重合的开发组、最终 Top-10、每路候选 20 下，英文 R4 为 3/4，Dense 为 2/4；中文两者均为 3/4，Dense 的 nDCG@10 为 72.2%，高于 R4 的 59.0%。扩大到全部诊断题后，英文在该预算下二者同为 6/13，中文 Dense 为 5/13、R4 为 4/13。若需一个跨语言的多跳基线，Dense 较稳妥；单跳可以保留 R4 作对照。
- **候选生成和排序都是瓶颈。** 在全部 26 条多跳语言轨、英文原题和中文 B、候选 20 下，R4 失败 16 条。11 条在融合并集就缺证据，4 条的 RRF 和重排都未能让已召回的证据进前 10，另 1 条由重排挤出。在 Gold 无重合的 8 条轨中，候选池均齐全，最终失败的两条都卡在 Top-10 排名。处理优先级取决于目标样本的候选池覆盖率。
- **Hybrid 暂用每路 20、最终 10；Dense 单路用 10。** R4 在无重合组从 10 扩到 20 救回 1 条英文轨，再扩到 30 无增益；中文三个深度同为 3/4。全部诊断题中，英文 R4 从 6/13 到 6/13、7/13，中文始终为 4/13。各语言 R4 深度配对的双侧精确检验均为 `p=1.0`，样本不足以证明深度提升有普遍成效。20 到 30 的 R4 多跳 P50 增加约 71–95 ms。Dense 取 10、20、30 时的 Top-10 满召回相同。
- **中文保留 Dense 中文输入，BM25 可接英文词法线索。** B 使无重合组的中文 BM25 单跳 FullRecall@10 从 12/68 升至 48/68，多跳从 0/4 升至 1/4；R3/R4 的多跳最终满召回均为 3/4，与 A 相同。英文线索有助于补充候选，现有 RRF 对单路证据的优先级仍需关注。
- **Evidence Merge 值得做小规模定向消融，优先级低于候选生成和子查询 Top-10 排序。** D 回放的 26 条轨中，子查询并集满召回 8 条，生产合并剩 7 条；无重合组并集和生产合并均为 4/8。可固定总预算比较按目标保留证据的方式。取消 Article Cap 的回放只保住 6/26，且在 `m05/en` 丢失现有合并成功保住的附件证据。

## 核心实测

运行时间为 2026-12-10 19:52:55–20:06:24（上海时间）。在 Windows 的现有 `regulens` Conda 环境运行 94 道题的两条语言轨，共 3,008 个模式评分条件和 43 次历史子查询回放。65 个项目测试通过。另核对 188 条逐题记录、1,152 行汇总、两套模型历史指纹、输入输出 SHA-256、锁定题隔离以及历史 FullRecall 公式。 [运行清单](../evaluation/runs/retriever_round1/measured/manifest.json)

下表每格为 **最终 FullRecall@10 / 整个候选池 FullRecall**，分母按语种和样本范围计算。中文使用 B 组，R3 和 R4 看到的候选池一致。

| 题组 | Candidate K | R1 Dense | R2 BM25 | R3 Hybrid | R4 Hybrid + 重排 | R4 P50 / P95，ms |
| --- | ---: | --- | --- | --- | --- | ---: |
| 英文，多跳，无 Gold 重合 | 10 | 2/4 · 2/4 | 2/4 · 2/4 | 2/4 · 3/4 | 2/4 · 3/4 | 482 / 530 |
| 英文，多跳，无 Gold 重合 | 20 | 2/4 · 3/4 | 2/4 · 2/4 | 2/4 · 4/4 | 3/4 · 4/4 | 608 / 670 |
| 英文，多跳，无 Gold 重合 | 30 | 2/4 · 4/4 | 2/4 · 2/4 | 1/4 · 4/4 | 3/4 · 4/4 | 702 / 792 |
| 中文，多跳，无 Gold 重合 | 10 | 3/4 · 3/4 | 1/4 · 1/4 | 3/4 · 3/4 | 3/4 · 3/4 | 494 / 534 |
| 中文，多跳，无 Gold 重合 | 20 | 3/4 · 4/4 | 1/4 · 1/4 | 3/4 · 4/4 | 3/4 · 4/4 | 620 / 713 |
| 中文，多跳，无 Gold 重合 | 30 | 3/4 · 4/4 | 1/4 · 2/4 | 2/4 · 4/4 | 3/4 · 4/4 | 691 / 787 |
| 英文，多跳，全部诊断 | 10 | 6/13 · 6/13 | 4/13 · 4/13 | 5/13 · 7/13 | 6/13 · 7/13 | 521 / 583 |
| 英文，多跳，全部诊断 | 20 | 6/13 · 7/13 | 4/13 · 4/13 | 4/13 · 8/13 | 6/13 · 8/13 | 643 / 774 |
| 英文，多跳，全部诊断 | 30 | 6/13 · 8/13 | 4/13 · 6/13 | 3/13 · 9/13 | 7/13 · 9/13 | 738 / 880 |
| 中文，多跳，全部诊断 | 10 | 5/13 · 5/13 | 2/13 · 2/13 | 4/13 · 5/13 | 4/13 · 5/13 | 497 / 538 |
| 中文，多跳，全部诊断 | 20 | 5/13 · 7/13 | 2/13 · 2/13 | 4/13 · 7/13 | 4/13 · 7/13 | 607 / 685 |
| 中文，多跳，全部诊断 | 30 | 5/13 · 8/13 | 2/13 · 4/13 | 3/13 · 8/13 | 4/13 · 8/13 | 693 / 816 |

### 候选深度、BM25 和重排

**BM25 扩充池，同时可能降低 Hybrid 最终排名。** 候选 20 时，全部多跳英文的 RRF 并集找齐 8/13，Dense 池找齐 7/13，但 RRF Top-10 从 Dense 的 6/13 降到 4/13，两条倒退且没有反向新增。中文 B 的并集与 Dense 池同为 7/13，最终从 5/13 降到 4/13。RRF 的等权参数解释了这种情况。即使两路都只排第 30，双路得分 `2/(60+30)` 仍高于单路第 1 的 `1/(60+1)`。增大候选深度可以引入更多两路重叠项，单路排名很高的必要证据也会降位。无重合组的平均并集从英文 16.0 条、中文 16.5 条增加到 46.25 和 47.25 条，R3 的最终满召回反而各少一题。

**Cross-Encoder 会挤出必要证据，收益随问题和语言变化。** 候选 20 时，全部诊断多跳英文由 R3 到 R4 改善 3 条、倒退 1 条、9 条持平；中文 B 的 13 条满召回全部持平，HitRate@10 从 11/13 到 12/13。无重合的单跳英文从 R3 到 R4，nDCG@10 从 82.9% 升至 86.8%，FullRecall 均为 66/68；对应的中文 B 从 72.6% 升至 82.4%，FullRecall 从 64/68 升至 67/68。本次观察到重排造成完整组丢失的个案，其中同题 nDCG 也下降。整体相关性改善与局部必要证据降位应分别判断。

| 多跳，无 Gold 重合，Candidate 20 | 模式 | HitRate@10 | Chunk Recall | Group Recall | FullRecall | MRR | nDCG | Article Recall | P50 / P95，ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 英文 | R1 | 100% | 75.0% | 75.0% | 50% | 87.5% | 69.3% | 75.0% | 374 / 445 |
| 英文 | R2 | 75% | 62.5% | 62.5% | 50% | 45.8% | 43.7% | 75.0% | 4 / 5 |
| 英文 | R3 | 100% | 75.0% | 75.0% | 50% | 81.2% | 65.1% | 87.5% | 25 / 40 |
| 英文 | R4 | 100% | 87.5% | 87.5% | 75% | 68.8% | 67.1% | 87.5% | 608 / 670 |
| 中文 B | R1 | 100% | 87.5% | 87.5% | 75% | 75.0% | 72.2% | 87.5% | 375 / 382 |
| 中文 B | R2 | 50% | 37.5% | 37.5% | 25% | 50.0% | 37.3% | 50.0% | 2 / 2 |
| 中文 B | R3 | 100% | 87.5% | 87.5% | 75% | 62.5% | 62.7% | 87.5% | 19 / 19 |
| 中文 B | R4 | 100% | 87.5% | 87.5% | 75% | 52.1% | 59.0% | 87.5% | 620 / 713 |

延迟随模型切换和调用顺序变化。R1 通常承接上一条件在 GPU 上留下的重排模型，紧随后执行的 R3 多数可复用 R1 的 GPU 驻留模型。中文 A/C 共享 B 的 Dense 观察值，R3 通常自行承担模型切换。延迟表反映本次串行混合负载。

### 中文 BM25 输入

| 无 Gold 重合，Candidate 20 | BM25 单跳 Full@10 | Hybrid 单跳 | Hybrid + 重排单跳 | BM25 多跳 | Hybrid 多跳 | Hybrid + 重排多跳 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A 原始中文 | 12/68 | 64/68 | 65/68 | 0/4 | 3/4 | 3/4 |
| B 字典扩展及显式法条 | 48/68 | 64/68 | 67/68 | 1/4 | 3/4 | 3/4 |
| C 配对英文 Oracle | 60/68 | 67/68 | 67/68 | 2/4 | 4/4 | 3/4 |

在全部 94 条中文轨中，A 有 16 条没有英文索引词项，BM25 返回空候选；B 和 C 均无空候选。平均命中的去重词项数从 A 的 1.2 个增加至 B 的 7.1 个、C 的 17.8 个。BM25 的通用 Unicode 分词会将连续中文视为一个词项，英文法律引用规则只识别英文写法。夹带的英文缩写或数字可产生候选，且部分词项过于常见。B 是固定词法扩展，可能漏掉同义表述及未列入规则的数量条件。如 `m05/zh` 的“生物特征识别”没有命中词表中的“生物识别”，`m03/zh` 的 `10^26` 没有进入扩展后的 BM25 查询。C 衡量提供更完整英文线索时的机制差异，只用于诊断。

## 实际调用链

| 入口 | 查询来源 | 每路候选 / 融合 / 最终预算 |
| --- | --- | --- |
| Stage 03 `Retriever.retrieve` | 每路可独立传参。未显式传入时回退到调用方原问题 | 单路模式直接用请求的 `top_k`。Hybrid 两路默认各 20，RRF 平滑参数 60。Cross-Encoder 处理完整去重并集，默认最终返回 5 |
| Stage 03.2 历史评测 | Dense 和重排各用本语言原题，两条语言轨的 BM25 都用配对英文原题 | 每路 20，最终 10 |
| Stage 04 Agent | A 用原题三路直查；B 用规则子查询，稀疏路可直接收到中文片段；C–E 从扩展结果取 `sparse_query`，原题和目标上下文进入 Dense 与重排 | 每个实际调用均为 `hybrid_rerank`，显式 `top_k=AgentConfig.top_k`，默认 10；两路仍采用 Retriever 配置中的 20。相同三路查询复用 |
| Stage 05 独立 Retrieval Evaluation | 原题直接传给 Retriever，未设置分路输入 | 显式 `top_k=max(cutoffs)`，Hybrid 的两路候选深度仍来自 Retriever |

RRF 对每个 Chunk ID 累加各路的 `1/(60+rank)`，同分按 Chunk ID。Cross-Encoder 按原始 logit 排序，同分沿用 RRF 名次。两者都接收带结构位置和标题的英文 Chunk。Stage 03 的显式元数据过滤在候选生成时施加，这几条评测调用的过滤参数为空。Stage 04 在返回候选上进行去重、按目标轮转及总量截断。B–E 还按 CELEX、版本和 Article 限制每条最多 3 个 Chunk，再交给覆盖判断。去重保留检索来源。关联目标如果没有通过前置覆盖，可以根本没有检索调用。 [Retriever](../src/regulens/retrieval.py) · [Stage 04 调用](../src/regulens/agent.py) · [合并实现](../src/regulens/agent_retrieval.py) · [Stage 05 调用](../evaluation/run.py)

## 设计与计分

- 使用 Stage 03.2 已映射 Gold、活动英文快照的 1,135 个 Chunk、已有 Qdrant/BM25 索引及 BGE-M3 和 BGE reranker。R1 Dense、R2 BM25、R3 Hybrid、R4 Hybrid + Reranker。候选 K 为每路的深度，取 10、20、30；最终预算固定 10，另评分前 1、3、5。单路 API 用候选 K 取得完整候选，统一按最终预算评分。Hybrid 无独立的融合池上限，同一比较条件要求重排前后候选集合及 RRF 名次完全一致。
- 英文原题与中文 B 组测三个候选深度。中文 A/B/C 在生产默认候选 K=20 上作单变量对照。A 直接提交中文。B 仅用原题命中的通用中英术语表、原题显式法条坐标及已有英文缩写构造词法线索。C 用 Benchmark 配对英文原题，只作 Oracle 查询输入诊断。中文三组的 Dense 和重排均保持中文原题。C 的 Top-K 实测值可有升有降。逐题记录实际输入、匹配规则、索引词项和排名。
- 从 110 个已映射题组中排除 Agent Quality 锁定测试对应的上游题 ID 和 Stage 04 历史 Holdout ID。剩余 94 对中英问题，81 单跳、13 多跳。另按是否与留出或锁定的 Gold Chunk 重合标记。证据无重合的开发组有 72 对，其中多跳 4 对；其余 22 对只辅助解释机制。Stage 05 Draft 标签仅用于开发目标诊断。这批题及历史运行已有暴露，用于确定下一轮验证条件。
- 历史 FullRecall 的判定保留为所有 Gold 引用组均完整，每组需要其全部映射 Chunk。Multi-hop FullRecall 只在多跳题求平均。HitRate 为至少命中一个 Gold Chunk；Chunk Recall 分母是去重后的 Gold Chunk 数；Gold Group Recall 的分子是完整命中的组数；MRR 与 nDCG 用二元 Chunk 相关性；Article Recall 对 Gold Article 按 CELEX 和条号去重，无 Article Gold 的题不计入该列。候选池 FullRecall 在全池计算，与最终 @K 指标分开保存。百分位延迟为预热后单机串行 API 的端到端调用耗时，包含现有 CUDA 驻留切换和实验观察开销。
- 子查询回放读取历史策略 D 已记录的三路查询、目标和轮次，在每路 20、最终 10 下重新检索。各调用报告所命中的整题 Gold 引用组；`m11` 另核对可对应的 Draft 目标 Gold。比较各子查询 Top-10 的并集、同预算无 Article Cap 合并以及现行 Article Cap 合并。依赖导致未执行的目标保留在原计划中。

## 逐题失效证据

候选丢失以实际池成员判定。完整证据已进入融合池时，进一步区分 RRF 和重排都排在最终预算之外、只在重排后跌出最终预算，以及原 RRF 排不进前 10 而被重排救回。空名次表示对应候选池未召回该 Chunk。

| 问题与 Gold | Candidate K | Dense | BM25 | RRF | 重排 | 诊断 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `m03/en`，Article 51(2) | 20 | — | 10 | 16 | 24 | BM25 补足候选池；两种融合排序均未交付阈值证据。Article 53(2) 始终在首位 |
| `m03/zh` B，Article 51(2) | 10 | — | — | — | — | 两路均缺，重排池没有该证据 |
| `m03/zh` B，Article 51(2) | 20 | 16 | — | 26 | 30 | 扩深后进入候选池，最终 @10 仍只有 Article 53(2) |
| `m03/zh` C，Article 51(2) | 20 | 16 | 10 | 9 | 28 | 只换 BM25 查询即可让 RRF 满召回，随后 Cross-Encoder 将阈值证据移出 Top-10 |
| `m05/en`，Annex III(1)(a) | 20 | 5 | — | 18 | 8 | BM25 改变融合顺序并挤出 Dense 的高风险分类证据，重排将其救回 |
| `m05/zh` B，Annex III(1)(a) | 20 | 7 | — | 17 | 17 | Dense 前 10 已有两组，融合后失去附件证据，重排仍排在第 17 |
| `x74/en`，Article 52(1) | 20 | 13 | — | 23 | 5 | 候选 10 时两路都缺。扩到 20 后由 Dense 找到，重排将该证据送进 Top-10 |
| `x76/en`，Annex III(4)(a) | 20 | 5 | 2 | 2 | 13 | 两路都找到附件，重排保留首位 Article 26(7) 却挤出附件，FullRecall 由 1 降到 0 |

子查询回放也暴露预算交互。以 `m05/en` 为例，历史 D 的 `q1` 重排返回 Article 5(1)(h)（第 5），`q2` 返回 Annex III(1)(a)（第 9）。子查询 Top-10 并集包含两组。去除 Article Cap 的轮转 Top-10 只能保留 Article 5 组，现有 Cap 限制同一 Article 的候选后，两组都保留。`m05/zh` 只执行了一个目标，附件排名第 17，合并阶段没有机会补回。

- `m11/zh` 有两个开发 Draft 目标。披露目标 `q1` 的 Article 50(1) 重排第 1，已交付。罚款目标 `q2` 的 Article 99(4)(g) 在 Dense 第 3、BM25 第 1、RRF 第 1，重排后第 14。中文三路查询都已实际发出，罚款证据在合并之前丢失。英文轨只执行了 `q1`，历史计划保留了未执行的罚款目标，且唯一一次调用中的罚款 Gold 从 RRF 第 4 降至第 36。
- `m12` 的第 5 条第 1 款在历史 Gold 中含三个必要 Chunk。英文 `q1` 和 `q2` 各自的完整池均缺同一个 Chunk，中文两次调用的完整池都只有这组三个 Chunk 中的一个。即使日期和罚款组均已进入子查询最终并集，仍无法满召回；故障发生到候选生成阶段。
- `m06/zh` 的 `q2` 将附件 III(4)(a) 排在第 8，两个子查询的 Top-10 并集命中这个组，两种轮转合并均在总量截断时漏掉它。有无 Article Cap 的结果相同。其余两个 Gold 组已在子查询最终并集中缺失，修复轮转淘汰也只能提升 Group Recall。
- `x76/en` 的两次回放把附件 III(4)(a) 分别排第 9 和第 8，Article 26(7) 两次均排第 1。并集满召回，有无 Article Cap 的最终合并都漏掉附件组。这是本次回放中唯一一个可通过重新分配合并预算恢复 FullRecall 的题次。

## 历史基线与参考实现

Stage 03.2 的多跳 FullRecall@10 在英文轨为 Dense 11/19、BM25 5/19、Hybrid 5/19、Hybrid + Reranker 10/19。中文轨使用配对英文 BM25，四组依次为 9/19、5/19、8/19、8/19。Stage 04 Pilot 的多跳样本为 4 次语言调用，五种策略均为 0/4，后续 Holdout 为 3/4。Stage 05 扩充的历史全量复跑中，策略 B 的多跳 FullRecall@10 为 17/38，工作流之间同时存在规划、关键词扩展、合并与纠错差异。本轮通过固定问题、Gold 和候选轨迹来隔离 Retriever 因素。 [Stage 03.2 报告](evaluations/stage_03_2_bilingual_report.md) · [Stage 04 报告](evaluations/stage_04_report.md) · [Stage 05 全量复跑](evaluations/stage_05_report.md)

StrucChunk 在生成 Chunk 时尽量保留法律节，将文档、章节和条号用作层级上下文，再在正文后附可解析引用目标的短摘要。这些结构与引用文本进入 Dense 和 BM25 检索输入。其 Hybrid 用 BGE-M3 与 BM25 各取最终预算的两倍，再用 RRF（平滑参数 60）取最终 Top-K。本轮借鉴分开观察通道路数、深度与融合排名，保留 ReguLens 当前的上下文和索引。 [StrucChunk 切块实现](https://github.com/SinghSuryaDeep/legal-rag-strucchunk-1/blob/main/src/chunkers/strucchunk.py) · [融合实现](https://github.com/SinghSuryaDeep/legal-rag-strucchunk-1/blob/main/src/retrievers/hybrid_retriever.py)

Legal RAG Bench 在同一 QA split 上交叉遍历 Embedding、生成模型及 K，加载各自持久化索引，逐题保存实际检索上下文及相关 passage 是否进入上下文。它将证据送达与答案裁决分别记录。本轮固定模型、问题和法条映射，使用相同题和检索预算比较，每条必要法律证据仍按 ReguLens 的 Gold 引用组计分。 [Legal RAG Bench 评估实现](https://github.com/isaacus-dev/legal-rag-bench/blob/main/eval.py)

## 复现与交付

```powershell
$py = 'G:/AI/envs/regulens/python.exe'
& $py -X utf8 scripts/retriever_ablation.py --prepare-expansions --expansions evaluation/runs/retriever_round1/expansions_rerun.json
& $py -X utf8 scripts/retriever_ablation.py --expansions evaluation/runs/retriever_round1/expansions_rerun.json --output evaluation/runs/retriever_round1/rerun
```

[实验脚本](../scripts/retriever_ablation.py) · [配置与固定词表](../evaluation/retriever_ablation.toml) · [逐题 JSON](../evaluation/runs/retriever_round1/measured/cases.json) · [汇总 CSV](../evaluation/runs/retriever_round1/measured/summary.csv) · [失败明细和配对比较](../evaluation/runs/retriever_round1/measured/failures.json) · [运行清单及 SHA-256](../evaluation/runs/retriever_round1/measured/manifest.json) · [B 组查询来源](../evaluation/runs/retriever_round1/expansions.json)
