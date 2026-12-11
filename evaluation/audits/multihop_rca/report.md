# ReguLens 多跳法律检索根因审计

## 1. Executive Summary

**本轮最大失效发生在候选生成阶段。** 英文原题、中文 B 词表、每路 20 条候选、最终 10 条的协议下，R4 有 16/26 条语言轨失败。11 条已在 Dense 与 BM25 的并集缺失必要证据，4 条的候选池完整、但 RRF 与重排都没把证据送入前 10，1 条由重排挤出必要证据。8 条 Gold 无重合轨中，候选池全部完整，2 条最终失败均发生在排名阶段。失败重心取决于样本。 [原始逐题记录](../../runs/retriever_round1/measured/cases.json) · [审计统计](diagnosis.json)

**按法律目标重写查询可以找回多数遗漏，但拆题本身的净收益尚未隔离。** 对 13 题使用知晓目标证据的英文查询，子查询前 10 并集找齐 12/13，同样用生产合并规则和全局 10 条预算后为 10/13。英文原题 R4 为 6/13，历史策略 D 回放并集和合并均为 4/13。人工查询同时改变了措辞、法律线索和查询次数。中文轨共享同一套英文对照，其结果只能用于检验英语输入可达性。对 34 次历史自动查询固定候选池，单独去掉 Cross-Encoder 输入末尾拼接的原题，恢复了 m11/zh 和 x76/zh 的子查询并集满召回。应用同一合并规则后，m11/zh 与 x76 双轨共三条轨恢复最终满召回。 [人工查询及排名](focused_en.json) · [固定池重排对照](rerank_query_control.json)

**Gold 已入库，已定位到文本与 Agent 控制流缺陷。** 13 道多跳题的 21 个唯一 Gold Chunk 均存在于活动语料、BM25 发帖表和隔离 Qdrant 副本。第 51(2) 条上标在实际索引正文中展平为 1025，影响检索或引文时的数值语义，具体排名损失尚未隔离。m11/en、x74/en 的必要后续目标因前置目标未达到 Covered 而从未执行。m11/en 的披露 Gold 已在合并后的证据中，历史 Coverage 仍给出 Unanswerable，随后也没有 rewrite。 [完整性证据](integrity.json) · [历史策略记录](../../../data/retrieval/stage_05_stage04_full.json)

**优先顺序**为目标级查询及其执行覆盖、固定候选池的目标内重排与最终证据预算、阈值及法律引用的文本保真。图扩展已有可复核个案，Parent-Child 有可定点验证的分片场景。现有样本不足以支持引入通用 GraphRAG 或替换框架。

## 2. Failure Analysis

### 样本、口径和证据

- 审计第一轮全部 13 道多跳题和 26 条语言轨，包含 R1–R4 各深度、中文 A/B/C、以及历史 Agent A–E。R1 为 Dense，R2 为 BM25，R3 为两路 RRF，R4 为同一并集上的 Cross-Encoder。主统计固定英文原题、中文 B、每路 K=20、最终 K=10。原题、完整 Gold、各阶段名次、子查询执行和合并结果逐轨列出。 [26 条逐题表](cases.md) · [原始汇总](../../runs/retriever_round1/measured/summary.csv) · [原始失败明细](../../runs/retriever_round1/measured/failures.json)
- 核对了运行清单声明的输入、输出和快照 SHA-256。逐条件复算历史 FullRecall：每个 Gold 引用组的全部 Chunk 均须出现，所有组完整才计 1。9 道题与留出或锁定 Gold 共享 Chunk，另外 4 道用于无重合对照。历史 Agent 的生成模型和实际输入以历史档案为准，人工试验使用固定查询。 [实验配置](../../retriever_ablation.toml) · [运行清单](../../runs/retriever_round1/measured/manifest.json) · [实验调用与计分](../../../scripts/retriever_ablation.py#L85)
- 补测 Dense 对现有 Qdrant 向量做全库精确检索。26 条轨各返回 1,135 个点，历史 Top-30 中出现的 Gold 名次均复现。BM25 复算完整正匹配列表，每个条件的历史 Top-20 候选 ID 顺序均复现。逐题 JSON 保留原题历史 Top-10/20/30、精确 Dense Top-100、Gold 实际输入和出处、BM25 查询词频及全排名、D 回放的实际三路输入与 Gold 名次、历史合并及覆盖判定。真实 LLM 重跑、用于人工诊断的查询对未见题的表现、以及没有执行的历史子查询的排名均未知。 [逐题 JSON](diagnosis.json) · [全库精确 Dense](dense_exact.json) · [完整 BM25](bm25_full.json)

### Gold、文本和索引

活动指针指向 4d1dcc6a4601… 快照。已映射语料的 91 个唯一 Gold ID 均为活动检索语料成员。审计题记录的 Gold 组与映射一致，Chunk 的 CELEX、结构路径、已记录核验短引均匹配。活动 JSONL 与只读 SQLite 的检索数据完全相同。BM25 的全部 payload、文档长度和重算 postings 完全相同。隔离 Qdrant 副本的集合元数据、维度、余弦配置、点数、UUID 和 payload 全部匹配，并逐点检查向量维度及归一化。活动语料通过唯一 Chunk ID 检查。不同节点重复正文与重复 ID 是不同情况，人工发现的排名损失没有归因到 ID 冲突。未对外部基准的未映射或非当前版本问题作重新标注。 [读取及正文构造](../../../src/regulens/retrieval_data.py#L49) · [BM25 校验与构建](../../../src/regulens/bm25.py#L45) · [Qdrant 校验](../../../src/regulens/dense.py#L69) · [外部 Gold 映射](../../../data/evaluation/external/eu_ai_act_qa_bilingual/gold_mapping.json)

- m06 的 Annex III(4)(a) 与 m11 的 Article 99(4)(g) 都在父级文本内，坐标较粗但正文包含具体子项。m13 的 53(1)(a)/(b) 两组共用一个 53(1) Chunk。a04、x71、m12 的 113(a) 与 a11 的 113(c)(i) 也共用 Article 113 第三自然段。相同 Chunk 被不同组引用是现有映射设计。 [坐标与嵌入式条款映射](../../../src/regulens/external_benchmark.py#L45) · [映射核对](../../../docs/evaluations/external_benchmark_mapping.md)
- m12 的 Article 5(1) 包含 51 字符引句及 (ba)、(bb) 两个子 Chunk，三者须齐。两次英文 D 调用的完整池均无 (ba)，中文两次完整池都只有引句。把三条人工查询的完整池取并能够覆盖 5(1) 三片，前 10 并集仍只交付罚款组。该组同时暴露原题选候、局部排序和合并的约束。是否需要取回整个父段仍待定点对照，因为全父段会带入其他禁止行为。 [分片生成与父子关系](../../../src/regulens/legal_chunks.py#L26) · [m12 逐轨 Gold](diagnosis.json)
- 21 个 Gold 正文长度为 51–1,508 字符，中位 567。活动语料的中位 357、最大 4,905，11 条超过 3,200；本次失败无证据表明因 1,024 token 截断。形态主要是条款段落和附件结构单元。章节、节、条、附件及父子路径保存在元数据；用于三路索引/打分的是 Article/Annex/Recital 坐标、Article 段号、现有 context/title 与正文。Chapter/Section 的标题或编号、Point 坐标和父引句没有统一显式拼接，正文可能自行携带。 [切分与 lineage](../../../src/regulens/legal_chunks.py#L26) · [contextual_text](../../../src/regulens/retrieval_data.py#L91) · [模型截断](../../../src/regulens/retrieval_models.py#L96)
- 第 51(2) 条 Gold 正文包含训练浮点运算量及阈值，但 Formex 的指数 25 展平后变为 1025，涉及本轮 m03、x74 共 4 条轨。x74 原题仍能在两种语言找到该条，不能从展平直接推断 4 次召回失败。x71 的目标 Chunk 用 Directive 2011/93/EU Article 2(c)/(e) 指代材料类型，正文没有原问题的常见术语。这是不同于结构丢失的词义桥接任务。 [文本渲染](../../../src/regulens/text_renderer.py#L30) · [Formex 复核记录](../../../docs/evaluations/external_benchmark_mapping.md) · [实际输入](diagnosis.json)

### Dense、BM25、RRF、Cross-Encoder

| 原题 K=20 | 英文 /13 | 中文 B /13 |
| --- | ---: | ---: |
| Dense 候选池 FullRecall | 7 | 7 |
| BM25 候选池 FullRecall | 4 | 2 |
| RRF / CE 共同候选池 FullRecall | 8 | 7 |
| Dense Top-10 | 6 | 5 |
| BM25 Top-10 | 4 | 2 |
| RRF Top-10 | 4 | 4 |
| Cross-Encoder Top-10 | 6 | 4 |

- Dense 的查询向量由调用方实际原题或指定三路输入生成，语料端才统一拼结构标题。生产实现为 BGE-M3 CLS、L2 归一化、余弦。全库补测表明，m06 的第 6(2) 条排名英文 207（0.5557）、中文 157（0.5765），第 99(4)(a) 条为英文 643（0.4788）、中文 594（0.4960）。a04 的日期条为 238/287，a11 为 452/279。把 Dense 扩到 50 后英中各 8/13 齐备，扩到 100 后为 9/13 与 8/13，所有 Gold 均在全库精确结果中出现。这里的主要区别是相关证据排序很深与候选窗口内遗漏。 [Dense encode/build/search](../../../src/regulens/dense.py#L21) · [精确排名](dense_exact.json)
- BM25 实施 NFKC、casefold、Unicode 词和专门的英文法律词项规则，连续中文通常形成较长词项。中文 A 的 13 条多跳轨中有 2 条完全无索引词项，4 条轨至少有一个 Gold 零匹配。A/B/英文 Oracle 平均命中词项 1.54/9.38/22.00，BM25 Top-10 满召回 0/2/4。Hybrid 为 4/4/6，R4 三组均为 4/13。m05 中文 B 有 remote/identification 等线索，但字典漏掉“生物特征识别”，附件正文虽与 B 有词项重合，完整 BM25 排第 24。m03 中文 B 缺算力量级和浮点运算，第 51(2) 条排名 51，英语原题同组为 10。中文线索缺漏只解释部分结果。 [BM25 tokenize/search](../../../src/regulens/bm25.py#L30) · [扩展记录](../../runs/retriever_round1/expansions.json) · [词项与频次](bm25_full.json)
- 英文 13 条原题的全部 Gold 都有 BM25 正匹配，但 9 条不能在每路 20 找齐。m06 在第 99(4) 条命中 Article 16，问题用 fine/provider，正文用 fines/providers，BM25 无词干归并，这两组单复数未计为匹配，该条第 62，招聘附件第 1。第 6(2) 条只有高风险、AI 等泛词连接，排名 324。使用聚焦于“Annex III listing rule”和 Article 16 “non-compliance … obligations”的两次英文查询，各目标进入相应 Top-10。 [逐词审计](bm25_full.json) · [人工排名](focused_en.json)
- RRF 完整处理去重并集，等权累加 1/(60+rank)。两路均第 20 的 0.025 高过单路第 1 的约 0.0164。在固定 K=20 的 26 条轨上，RRF 相对 Dense Top-10 造成 3 次完整性倒退、0 次完整性新增，同时并集在英文多找齐 1 条。m05 附件是可复核的例子，英文 Dense 5 / BM25 22 / RRF 18 / CE 8，中文 Dense 7 / BM25 24 / RRF 17 / CE 17。这表明单路独有证据有结构性排序劣势，泛化收益须通过受控融合实验判断。 [fuse](../../../src/regulens/rrf.py#L20) · [逐题排名](cases.md)
- Cross-Encoder 给每个 query–Chunk pair 计算独立 logit，分数相同沿用 RRF 名次。它不会按 Gold 组或目标均衡决策。英文 R4 相对 R3 改善 3 条，倒退 1 条，中文均不翻转。x76/en 附件两路排名 5/2，RRF 2、CE 13，而告知条款始终靠前。m03/zh C 仅替换稀疏查询后，阈值 RRF 升到 9，CE 降到 28。 [检索候选及裁剪](../../../src/regulens/retrieval.py#L48) · [Cross-Encoder 排序](../../../src/regulens/reranker.py#L10) · [原始记录](../../runs/retriever_round1/measured/cases.json)

### 规划、依赖和人工对照

| 路径 | 英文直接 R4 | 中文直接 R4 | 历史 D 英 / 中 | 人工英语目标诊断 |
| --- | ---: | ---: | ---: | ---: |
| 子查询前 10 并集完整 | 6/13 | 4/13 | 4/13 · 4/13 | 12/13 |
| 最终全局 10，D/人工用生产合并规则 | 6/13 | 4/13 | 4/13 · 3/13 | 10/13 |

- 人工对照的关键证据为 m06（两路单次皆失、人工两查皆齐）、m03（阈值与豁免分别找齐）、a11（日期与简化文档分别找齐）。a04 和 x71 则各有一条目标清晰的日期查询单独命中两个组，说明“多跳证据”有时可由改写后的单查获取。x77 两种语言原题都齐全，历史单目标也能查齐。m12 是人工并集唯一失败。英文主轨的 7 条 R4 失败有 6 条在人工并集恢复，中文主轨的 9 条失败中有 8 条在共享英文并集恢复。人工合并仍在 m05、x71 丢组；并集的成功上界不能等同于答案上下文。 [人工查询](focused_en.json) · [原题、D 与人工逐题并排](cases.md)
- m03 双语与 m05/zh 把可独立查的法律目标合并为单次检索。a04、x71 双语也只执行一个目标，日期证据均未交付，但原因可同时是查询语义：日期是原题显式目标，并非计划文本完全省略。m12 计划确实拆开日期和罚款，却没有为 Gold 的禁令范围及例外分片安排明确取证。a11 双语两次查询都实际执行，日期子查询仍被同题技术文档证据支配。m06/en 已执行两个目标，q2 依赖 q1 并在第二轮解锁，缺失仍在候选前。 [规划提示](../../../src/regulens/agent_prompts/decompose.txt) · [_decompose、_ready、_expand](../../../src/regulens/agent.py#L157) · [逐轨计划、输入和覆盖](diagnosis.json)
- m11/en 和 x74/en 都缺执行 q2。_ready 只允许依赖全为 covered 的 pending 目标，计划校验只约束依赖合法性和顺序。m11/en 披露 Gold 在最后 merged 中，q1 被标 Unanswerable，q2 等待，且 Unanswerable 不在纠错目标内。x74/en 的 q1 历史计划还把数值破坏为 3 x 1:0^25，q1 重写后依然没有送达 Gold，期限查询也未开跑。对 m11/zh，q2 执行后罚款 Gold 在 Dense 3、BM25 1、RRF 1、CE 14，未进入任何后续 merge。依赖可被调度成功，子查询也可因重排丢证据。取消依赖的可恢复量尚未实测。 [Plan.valid_dependencies](../../../src/regulens/agent_schema.py#L51) · [_ready](../../../src/regulens/agent.py#L175) · [_coverage 到 _route](../../../src/regulens/agent.py#L288) · [历史执行](../../../data/retrieval/stage_05_stage04_full.json)
- 对 D 的 43 次历史查询回放，有 34 次 CE 输入末尾明确拼接原题。固定候选、RRF tie-break 和模型，先复现全部 34 次 Top-10，再只用原有子问题打分。m11/zh q2 罚款从 14 升到 1、披露从 1 降到 15，q1 仍保住披露。x76/zh q1 附件从 15 升到 4。两轨从并集不全到齐全，其他轨无并集满召回翻转。使用生产合并规则重放，x76/en 也因附件前移恢复最终满召回，共三条改善。x74/en 找回阈值但仍缺通知组。此对照隔离的是 CE 输入，Dense 是否受同样的原题拼接影响仍待检验。 [_expand 与 _correct](../../../src/regulens/agent.py#L184) · [固定池运行记录](rerank_query_control.json)

### 图、合并、覆盖与纠错

- 1,835 条引用记录中，内部 1,226 条有 1,071 resolved、144 unresolved、11 ambiguous；609 条外部记录均 unresolved，符合当前单法规索引的范围。真实边缺口包括 Article 113(3) 和附带字母点的引用，以自然段及复合点号表示时可失去精确匹配。以 m12 的日期 Gold 为起点，指向 Article 5(1) 的宽泛内部边已解析，但对 (ba)/(bb) 的精确边无法由它替代。x71 的 Directive 引用无法解析到活动语料，留下别名语义空缺。Graph 使用已合并且有支持或相关性标签的文本作种子，沿 resolved/internal 的出边扩展，最多深度 2、6 个 Chunk、每源引用 2 个；后代按快照顺序选取。 [引用解析 expressions/extract_references](../../../src/regulens/legal_references.py#L59) · [SnapshotEvidence](../../../src/regulens/agent_retrieval.py#L99) · [_cross](../../../src/regulens/agent.py#L352)
- 9/26 条轨的原题 R4 Top-10 有已解析出边可指到至少一个缺失 Gold 的祖先节点。让原题前 10 全部作种子，按生产扩展上限离线回放，4 条轨实际加到缺失 Gold，仅 x71/zh 在合并前恢复完整。m06 英文有入选文本引用 Article 6，Article 6(2) 仍在限额之外；x76 有 Annex III 宽引用，前两个后代没有给到招聘部分。历史 E 只在 m13/en、a11/en、x74/en 产生扩展，共 18 条边，无新增必要 Gold，最终满召回与 D 一致。这些观察支持检查边粒度和调度。 [逐题图探针](diagnosis.json) · [历史 E](../../../data/retrieval/stage_05_stage04_full.json)
- D 回放在子查询前 10 并集已有 8/26 齐全，生产 round-robin 合并后为 7/26，无 Cap 为 6/26。生产合并在 x76/en 造成唯一的满召回损失，在 m06/zh 与 m12 双轨还损失部分 Gold。x76/en 的附件在两个子查询各第 9/8，两用例的最终轮转都截掉它。m05/en 恰好相反，Article Cap 抑制同条候选挤占，保住附件，取消 Cap 就丢。_merge 先按目标和轮次交织、去重、施加条级 cap、全局截断，并没有基于目标相关性或组完整性的保留规则。 [合并实现](../../../src/regulens/agent_retrieval.py#L61) · [D 回放](../../runs/retriever_round1/measured/cases.json)
- Coverage 只评估计划里已搜索目标的 merged 候选，判断 Covered 时验证目标 ID 和证据 alias 的存在性。a11 双轨的日期目标均用第 11(1) 条文档 Chunk 标为 Covered，m06 双轨罚款用非目标 Gold 标为 Covered，m11/zh 的罚款也被判 Covered。人工对照与现有 Gold 的一致性可证明这些历史判定未识别基准缺口，不能据此对全部非 Gold 文本作法律充分性裁决。D 在 a11/zh、x74/en 两轨尝试纠错，历史批次里均没有新获得缺失组。x74/en 两次 rewrite 计数只对应一个新增检索批次，_correct 只去重三路 query signature、保留旧 CE 查询；计数本身不能证明实际搜索。retrieval_only 的 retrieval_complete 也只是终止状态。 [覆盖、纠错、路由与终止](../../../src/regulens/agent.py#L288) · [历史逐题执行](diagnosis.json)

## 3. Root Cause Ranking

16 条主失败的首个断点可相加为 11 候选池缺失 + 4 两种排序都超预算 + 1 只在重排后降出。下表按影响、直接证据与修复规模排序，使用的统计单位各自注明，不可跨行相加。

| 优先 | 类别 | 观察到的数量与影响 | 证据 / 修复成本 |
| --- | --- | --- | --- |
| 1 | Query formulation、Dense Retrieval、BM25 Lexical Matching | 11/16 主失败先缺候选。26 条轨中 Dense 池缺 12 条（英 6、中 6），BM25 池缺 20 条（英 9、中 11）。人工英文并集 12/13。 | 高。先测查询目标与三路输入，低至中。|
| 2 | Multi-hop Decomposition、Dependency Scheduling | m03 双轨与 m05/zh 三条轨把可独立目标压成单查询，a04 与 x71 四轨的日期未独立搜索，m12 两轨未单列禁令范围。另有 2 条必要 q2 未执行（m11/en、x74/en）。这些是不同缺口，不能把 9 条都归为显式遗漏。 | 计划、调度事实高可信，取消依赖的增益待测。中。|
| 3 | RRF Fusion、Reranker Ranking | 5/16 主失败的完整池被排序截断。RRF 对 Dense 造成 3 次整题倒退。CE 对 RRF 恢复 3、降出 1；固定池去原题恢复 D 并集 2 条。 | 高。低至中。|
| 4 | Candidate Depth Insufficient | K=20→30 新找齐两个池（x71/en、m11/zh），最终只恢复 x71/en。11 个 K=20 缺池仍有 9 个在 30 缺失。 | 高。改变深度成本低、推理开销增加。|
| 5 | Coverage / Corrective Retrieval | 明确的 D 缺口示例覆盖 m11/en、m11/zh、a11/en、a11/zh、m06/en、m06/zh 六轨；另有 x74/zh 的两目标 Covered 且前 10 无 Gold。D 两条实际有新增检索的纠错轨，均未获新目标组。 | 历史事实高、人工充分性标签仍需要。中。|
| 6 | Evidence Merge Budget Loss | D 4/26 条轨丢已检出的 Gold Chunk，x76/en 一条导致整题丢失。取消 cap 多亏损 m05/en。 | 固定回放证据高。中。|
| 7 | Chunk Granularity / Text Rendering | m12 双语受三分片联合取证约束。m03/x74 四轨共用一个指数渲染缺陷，归因到排名的净影响未知。 | 正文及结构证据高。格式修复低，重建实验索引中。|
| 8 | Cross-reference Expansion Limitation | 9 条轨有潜在直接路径，生产限额离线只补到 4 条，合并前仅 1 条齐备；历史 E 无新增 Gold。 | 受种子与边预算约束。定点解析改动低，全图策略高。|
| 9 | Gold / Corpus Mapping Error、Index Construction Error | 审计中的 21 个唯一 Gold 零缺失，已映射 91 个唯一 ID 全部存在，已验证语料和两索引一致。m12 的三片是原计分合同。 | 高，当前没有证据要求改映射或重建生产索引。|

## 4. Architecture Assessment

- **可保留**活动快照、稳定 ID、索引一致性校验、Dense 与 BM25 独立输入、候选阶段遥测、分组 FullRecall 和引文可追溯性。Dense 仍是必要对照：本轮原题跨语合计 11/26 满召回，R4 为 10/26。BM25 的补池收益和 Cross-Encoder 的英文明显个案收益支持继续作为可选排序路径。 [Retriever](../../../src/regulens/retrieval.py#L26) · [第一轮报告](../../../docs/retriever_round1_report.md)
- **明确缺陷**包括数字序列的显示与索引保真、目标证据不足时的 Covered 判定、待执行目标对语义覆盖的硬依赖，以及独立目标的 CE 查询拼回原题后可能重新混入另一意图。RRF 的偏重双路也有直接可复核的消融证据。 [渲染](../../../src/regulens/text_renderer.py#L61) · [Agent 控制流](../../../src/regulens/agent.py#L157) · [固定池重排](rerank_query_control.json)
- **复杂度尚未证明物有所值**。历史 A/B/C/D/E 的 26 轨最终满召回分别为 7/9/7/7/7。该比较同时改变规划、查询、覆盖、合并、纠错与图扩展，不能将差异归给 LangGraph 或单个开关。确定性阶段管道可以作为延迟与可调试性的对照。Parent-Child 优先在 m12 类多片组上试验，图扩展优先在已知跨引候选上试验。 [历史运行](../../../data/retrieval/stage_05_stage04_full.json) · [Stage 05 说明](../../../docs/evaluations/stage_05_report.md)

## 5. Recommended Experiments

所有实验单独输出日志，冻结活动快照或使用独立实验索引，保留历史 Gold 和同一 FullRecall 定义。先用本次样本验证机制，再使用按题意和共同 Gold 隔离的未暴露样本验证外推。

| 实验 / 假设 | 改变的变量 | 固定条件和样本 | 判读 |
| --- | --- | --- | --- |
| 1. 目标查询解决原题偏向 | 做双语配对，比较原题、单查询只改写、人工盲写目标、自动目标。人工仅看题，查询语言固定一致；另做中文只换 BM25 英文线索的交叉因子。 | 固定模型、快照、每路 20、全局 10。先看 m03/m06/a04/a11/x71/m12 与 m01/x77 对照，分别报告查询次数，增加相同预算的单次扩深对照。 | 同成本下目标查询提高完整候选池并在合并后保持，支持目标表达瓶颈；单改写等效说明应优先改措辞；只有增加调用数才改善说明预算混杂。 |
| 2. 真依赖与过强门控 | 固定历史 D 计划与模型输出，比较 Covered 硬门、独立目标并行、只对缺实体/日期等检索参数等待。先诊断解锁后的查询文本可构造性。 | m11/en、x74/en，m06/en 与 m13 双轨作已解锁对照；固定总调用上限、查询模板、候选深度、重排。 | 记录目标执行率、目标 Gold Top-10、完整率及新增调用。仅执行率提升表示还有查询或排名瓶颈；找齐对应 Gold 且最终可保住支持改门控。 |
| 3. 排名可否保留独有或目标证据 | 在同池做等权 RRF、单路保留槽、目标局部 CE 与全题 CE。分开比较，目标查询拼原题的 Dense 因子再独立测。 | m03 双轨、m05 双轨、m11/zh、x74、x76；固定候选集合、Top-10、模型及合并规则。 | Gold 进前 10，FullRecall 提高且单跳 nDCG 与无重合对照稳定，支持调整；若缺口在候选池，排名方案不应产生提升。 |
| 4. 合并是否损失可交付证据 | 在完全相同的子查询列表上尝试目标保留槽，分别有无条级 Cap，另设原轮转。 | x76/en、m05/en、m06/zh、m12 双轨及无损对照，最终上下文 10，固定各路候选和排序。 | x76 恢复且 m05 不退化支持保留槽；只增加未入池组的理论上界没有实践效果。测 FullRecall、组覆盖及占用。 |
| 5. 日期、数字和图是否应进入结构层 | 先单测正确渲染指数、规范同义词与数字表示；再分开试 Article 113 分点、m12 按父范围补片、精确法条边定向扩展与宽出边。 | 对 m03/x74、a04/x71/a11、m06/m12/x76 和单条规则对照。派生索引隔离，使用原 ID 或明确来源映射，与原 Gold 按提交的子 Chunk 核对，固定相同上下文预算。 | 检查数值保真、每组排名、命中正确子项与额外上下文成本。若原题深排名持续而目标改写有效，保留当前粒度；若定向补片稳定填全而少噪声，实施有限结构扩展。 |
| 6. 覆盖与纠错是否能识别并填补关键缺口 | 对同一 merged 多集离线加人工逐目标标签，比较现有 Coverage、逐目标缺项输出及同义/明确条号保守回退；再仅对确认缺失目标比较 rewrite 及其 CE 输入是否更新。 | m11、m06、a11、x74、m12 及成功对照。冻结 Gold 评分、模型、最多轮次及总调用预算。 | 看漏报、误报、实际新增查询数及新增组数。缺口识别改善但到达率不变时，再定位 rewrite 或候选；成功须在最终上下文可见。 |

## 6. Recommended Architecture

**已验证的基础**是固定快照与可审计 Chunk ID，同步检验向量与稀疏索引，保留原题 Dense、Hybrid 与可选重排为对照。每个目标记录实际三路输入、候选池、排序和最终上下文，便于追踪证据在哪一阶段消失。英文法律术语对中文 BM25 的作用已证实，混合排序能否利用这些线索则视目标和排名而定。

**待验证的管道**是先列出可独立查阅的法律事实，允许独立目标并行，有明确依赖参数时再二次检索。三路查询围绕当前目标构造，最终合并按目标覆盖和上下文总量控制。按明确条款定位的直接检索、父段补片和引用扩展作为可测的条件分支。Coverage 按已执行目标和缺失事实为下一次检索提供约束。先以现有框架实现可重放对照，再根据配对结果决定是否保留复杂的工作流分支。

### 复现与文件

- [逐题诊断表](cases.md) · [审计数据](diagnosis.json) · [完整性清单](integrity.json)
- [只读诊断脚本](probe.py) 读取现有 BM25。传入 --qdrant 指向隔离的持久化 Qdrant 副本可复做全库 Dense 和人工查询，脚本只读取集合和查询向量。GPU 对照校验本地模型指纹。此次副本位于临时目录，实验连接仅限本机。
- [固定池重排对照脚本](rerank_control.py) · [归并记录](assemble.py) · [生成逐题表](render_cases.py)。均用项目的 regulens Python 环境运行，导出至本审计目录。
- [第一轮实验报告](../../../docs/retriever_round1_report.md) · [实验配置](../../retriever_ablation.toml) · [原始运行清单](../../runs/retriever_round1/measured/manifest.json)。生产代码、Gold、索引和历史实验产物保持原样。


