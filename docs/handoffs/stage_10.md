# Stage 10 证据覆盖与排序恢复

> **Historical** · 新评测遵循 [Evaluation Framework V2](../evaluations/README.md)。

同一 Agent 首轮路径下，Final@10 FullRecall 为 **8/26（Legacy A）、15/26（Bilingual B）、22/26（恢复 C）**。四条 Stage 09 重点轨在 C 的最终证据命中为 m12/en 5/5、m12/zh 5/5、x71/zh 2/2、m03/zh 2/2。恢复仍采用显式开关。评测覆盖冻结集的首轮检索，生产默认保留 Legacy。

| 阶段 | FullRecall A / B / C | Chunk Recall A / B / C | MRR A / B / C | nDCG A / B / C |
| --- | --- | --- | --- | --- |
| Candidate@100 | 20/26 / 24/26 / 26/26 | 90.26% / 96.79% / 100.00% | 0.6154 / 0.5437 / 0.7670 | 0.3706 / 0.3808 / 0.4786 |
| Reranker@20 | 11/26 / 19/26 / 25/26 | 70.77% / 83.33% / 98.08% | 0.4996 / 0.5709 / 0.7987 | 0.3157 / 0.3956 / 0.5210 |
| Final@10 | 8/26 / 15/26 / 22/26 | 58.97% / 72.44% / 93.59% | 0.4911 / 0.5660 / 0.8702 | 0.2903 / 0.3735 / 0.5281 |

MRR、nDCG 和 Chunk Recall 按语言轨宏平均。复用冻结双语模型回复后，本次 B 有 26/26 条的逐阶段指标和必要证据名次与 Stage 09 历史 B 一致。

- 相对实际 Legacy Agent，C 新增完整轨 15 条（m03/en、m03/zh、m11/en、m11/zh、m12/en、m12/zh、m13/en、m13/zh、a04/zh、a11/en、a11/zh、x71/zh、x74/en、x74/zh、x76/en），退步 1 条（m05/en）。
- 相对本次 Bilingual Agent，C 新增完整轨 7 条（m01/zh、m11/en、m11/zh、a11/zh、x74/en、x74/zh、x76/zh），没有完整轨退步。

## 三种入口

| 入口 | 规划和检索路径 |
| --- | --- |
| Stage 08 规则式 Retriever | 直接调用 `Retriever.retrieve(question)`，按原题标点、时态句式拆分，原文直接送 Dense、BM25 和目标 CE。拆不到目标时用原题做 Global CE。Stage 09 的历史 A 属于此路径。 |
| Legacy Agent | `ReguLensAgent.invoke` 调用同一模型的 `understand → decompose → expand`，已有 LLM 分解与英文扩写。无前置依赖时 Dense 用子题及原题，BM25 用扩写的 `sparse_query`，目标 CE 用子题文本。前置证据就绪后的扩写也可把英文语义查询用于 Dense。关闭结构索引时逐目标走 Atomic 检索和现有 Agent 合并；开启结构索引时通过共享候选池，另保留原题的全局候选通道。 |
| Stage 09 Bilingual Agent | 同一 Agent 复用结构化双语目标。每个目标的英文表达送初始 Dense、BM25 和 CE，无有效计划时使用 Global CE。Stage 09 历史 B 将冻结计划直接送 Retriever；本次也经过真实 Agent 图。 |

本次 A、B、C 均调用 `ReguLensAgent.invoke(strategy="E", retrieval_only=True, stop_after_first_retrieval=True)`，分别使用 Legacy、冻结的 Stage 09 Bilingual、启用恢复策略的 Bilingual。评测在正常首次检索及 Agent 合并后结束。生产工作流随后还可做证据审核、扩写、跨引用及回答验证。固定首轮便于比较同一个 Candidate@100、CE@20 和最终上下文。

Legacy 计划由已有本机 `qwen3:4b` 生成并保存原始回复。B、C 在 Agent 的结构化模型接口重放 Stage 09 已存回复，继续走同一校验、补全和回退。三个臂对相同理解请求复用同一回复。评测只向模型提供运行时问题和规划上下文，检索完成后才载入必要证据标签。

同一 Retriever 固定了 Stage 09 知识快照、Atomic 和 Structural 两套索引及其指纹。固定 BGE-M3、原版 BM25、RRF 60、BGE-Reranker-v2-m3、候选 100、CE 前 20 评测窗口、最终 10 块和 4096 正文 token。Stage 08/09 的历史指标另列入口，避免直接用规则式历史 A 判断是否替换 Legacy Agent。

## 失败机制与修复

- **目标与候选的匹配。** 复用原计划和目标数，识别原题明确提出的透明度、情绪识别告知、招聘分类、适用日期及算力触发的时限等事实。每个目标仍有一个实际查询。使用适合英文本法规的术语，罚款和实质义务各自排序。日期用生效、适用与过渡用语，避免把公司规模和业务场景拼进日期查询。查询规范化只读取原题和已有目标。
- **候选保护。** a11/zh 在历史路径的日期证据来自 BM25，未在原语言 Dense 的前 100 命中；故本次直接补足日期词法表达。m06/zh 的历史分类证据来自词法与 Dense 的融合，修复从分类词汇入手。每个目标的 Dense、BM25 调用数保持原样。
- **最终证据选择。** 在 Agent 的 CE 轮转前 20 中逐次选择。候选关联到其最好本地 CE 名次的目标，名次并列可归入覆盖较少的目标。按本地名次乘以目标和法律单元的已有选择次数加一排序，使重复目标和法律单元的边际优先级递减。平分时按法条／附件、覆盖原子数和原轮转顺序决定。只使用目标内名次。跳过超出剩余 token 的块，继续检查可容纳的块。对已覆盖原子有重叠的块不再交付，同一 Article 仍可交付多块；结构块的原文及原子 ID 映射用于现有引用流程。

### 历史退步逐证据定位

下列名次来自 Stage 09 的历史 B，即在 Retriever 入口重放的双语计划。它说明回归最先发生的位置。实际 Legacy 的模型目标与多通道排名在后面的本次对照和逐证据文件中单列。

| 轨道和证据 | Stage 09 根因 |
| --- | --- |
| m01/zh · Article 50(3) | 候选第 1。告知目标遗漏了情绪识别，证据在该目标 CE 第 33，在禁止目标第 6，合并后第 10。前缀选择第 9 块已超预算，后面的较短法条未被尝试。 |
| m11/en · Article 50(1) | 候选第 98，披露目标 CE 第 9，合并第 15，前缀走满 10 个位置。宽泛的 chatbot/disclosures 表述与法条描述直接交互和告知的措辞不匹配。 |
| m11/en · Article 99(4) | 候选第 20，罚款目标 CE 第 34，合并第 50；首次丢失在 CE 前 20。处罚目标重复 chatbot 场景，弱化了违反透明度义务的法律关系。 |
| m11/zh · Article 50(1) | 候选第 58，披露目标 CE 第 20，合并第 28；首次丢失在 CE 前 20。 |
| m11/zh · Article 99(4) | 候选第 28，罚款目标 CE 第 21，合并第 30；首次丢失在 CE 前 20。 |
| a11/zh · Article 113 第 3 子段 | 旧规则式日期目标的原子 BM25 第 15、RRF 第 47。双语日期目标围绕企业规模和招聘语境展开，日期条款未进入任何对应的候选通道，首次丢失在候选。 |
| x74/zh · Article 52(1) | 候选第 47，时限目标 CE 第 8，合并第 17。三个目标的领先块包含重叠的算力和宽泛义务语境；旧选择用完 10 个位置。 |
| x76/zh · Annex III(4) | 候选第 8，分类目标 CE 第 29，合并第 55；首次丢失在 CE 前 20。告知义务在告知目标第 1，说明缺口来自分类目标。 |
| m06/en · Article 6(2)、Article 99(4)、Annex III(4) | 候选完整。分类查询混入题中用于罚款的 Article 16，分类和罚款条款合并第 31、58，附件第 17，前两项在 CE 阶段缺失，附件在最终选择阶段缺失。 |
| m06/zh · Article 6(2)、Annex III(4) | 分类条款未进入候选，附件候选第 12 但分类目标 CE 第 16、合并第 30。罚款条款在目标 CE 第 1、最终第 2。 |

上述八轨的 Stage 09 B 均有目标计划，失败与 Global CE 回退无关。m11/zh 和 x76/zh 的证据从目标局部排序到合并窗进一步后移，因而必须同时看局部名次与轮转名次。

### 实际 Agent 的重点轨复测

下面的单元格为 A / B / C。逐必要证据表内的三个位置依次表示候选、轮转 CE 全榜、最终名次。破折号表示缺失。

| 轨道 | Candidate@100 | Reranker@20 | Final@10 |
| --- | --- | --- | --- |
| m01/zh | 2/2 / 2/2 / 2/2 | 2/2 / 2/2 / 2/2 | 2/2 / 1/2 / 2/2 |
| m11/en | 2/2 / 2/2 / 2/2 | 1/2 / 1/2 / 2/2 | 1/2 / 0/2 / 2/2 |
| m11/zh | 2/2 / 2/2 / 2/2 | 1/2 / 0/2 / 2/2 | 1/2 / 0/2 / 2/2 |
| a11/zh | 1/2 / 1/2 / 2/2 | 1/2 / 1/2 / 2/2 | 1/2 / 1/2 / 2/2 |
| x74/zh | 2/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 | 0/2 / 1/2 / 2/2 |
| x76/zh | 2/2 / 2/2 / 2/2 | 2/2 / 1/2 / 2/2 | 2/2 / 1/2 / 2/2 |
| m06/en | 2/3 / 3/3 / 3/3 | 1/3 / 1/3 / 3/3 | 1/3 / 0/3 / 2/3 |
| m06/zh | 3/3 / 2/3 / 3/3 | 2/3 / 1/3 / 3/3 | 0/3 / 1/3 / 2/3 |

| 轨道 | 必要证据 | A 名次 | B 名次 | C 名次 | B → C 最佳目标 CE 名次 |
| --- | --- | --- | --- | --- | --- |
| m01/zh | Article 5(1)(f) | 3/3/3 | 4/5/5 | 2/5/5 | 3 → 3 |
| m01/zh | Article 50(3) | 1/2/2 | 1/10/— | 1/2/1 | 6 → 1 |
| m11/en | Article 50(1) | 35/7/7 | 98/15/— | 1/1/1 | 9 → 1 |
| m11/en | Article 99(4) | 10/95/— | 20/50/— | 2/2/2 | 34 → 1 |
| m11/zh | Article 50(1) | 1/2/2 | 58/28/— | 1/1/1 | 20 → 1 |
| m11/zh | Article 99(4) | 52/95/— | 28/30/— | 2/2/2 | 21 → 1 |
| a11/zh | Article 11(1) | 1/2/2 | 2/2/2 | 2/2/2 | 1 → 1 |
| a11/zh | Article 113 第 3 子段 | —/—/— | —/—/— | 1/1/1 | — → 1 |
| x74/zh | Article 51(2) | 2/15/— | 1/3/3 | 1/3/4 | 2 → 2 |
| x74/zh | Article 52(1) | 47/28/— | 47/17/— | 5/5/3 | 8 → 2 |
| x76/zh | Annex III(4) | 4/4/4 | 8/55/— | 1/1/1 | 29 → 1 |
| x76/zh | Article 26(7) | 19/3/3 | 15/2/2 | 21/2/2 | 1 → 1 |
| m06/en | Annex III(4) | 3/4/4 | 3/17/— | 1/1/1 | 9 → 1 |
| m06/en | Article 6(2) | 41/26/— | 7/31/— | 70/19/— | 17 → 10 |
| m06/en | Article 99(4) | —/—/— | 49/58/— | 30/12/8 | 36 → 6 |
| m06/zh | Annex III(4) | 2/14/— | 12/30/— | 1/1/1 | 16 → 1 |
| m06/zh | Article 6(2) | 80/35/— | —/—/— | 70/19/— | — → 10 |
| m06/zh | Article 99(4) | 89/19/— | 19/2/2 | 30/12/8 | 1 → 6 |

### 查询改动和选择反事实

查询表列出 B 到 C 实际改变的 CE 输入。Dense 与 BM25 同步使用新的英文查询；原目标及原语言文本均保留在轨迹中。

| 轨道 / 目标 | B 的英文 CE 查询 | C 的英文 CE 查询 |
| --- | --- | --- |
| m01/zh · q2 | notification requirements for healthcare applications with medical purpose for patient deployment in healthcare settings for medical reasons in the context of patient information disclosure under EU AI Act | deployers of emotion recognition systems inform natural persons exposed to the operation of the system |
| m11/en · q1 | disclosures required for chatbot providers under EU AI Act for user communication purposes in English EU AI Act regulation 2024/1689 | providers of AI systems intended to interact directly with natural persons inform them they are interacting with an AI system |
| m11/en · q2 | fines for non-compliance with disclosure requirements for chatbot providers under EU AI Act regulation 2024/1689 | administrative fines non-compliance with transparency obligations for providers and deployers |
| m11/zh · q1 | disclosures required from chatbot providers to users under Regulation (EU) 2024/1689 for AI systems that provide chatbot services as defined in the regulation, what specific information must be disclosed to users by chat | providers of AI systems intended to interact directly with natural persons inform them they are interacting with an AI system |
| m11/zh · q2 | fines applicable when disclosure obligations under Regulation (EU) 2024/1689 for chatbot providers are not fulfilled | administrative fines non-compliance with transparency obligations for providers and deployers |
| a11/zh · q1 | when does a medium-sized enterprise using an AI system listed in Annex III become subject to high-risk requirements under the EU AI Act for the first time in the English language text of Regulation (EU) 2024/1689 | entry into force and application dates high-risk AI systems shall apply transitional provisions |
| x74/zh · q2 | What must the provider do for an AI model trained with 3e25 floating point operations for training, under Regulation (EU) 2024/1689, in English AI Act context without specifying the time frame or consequences of non-comb | provider notification obligation for general-purpose AI model with systemic risk |
| x74/zh · q3 | When must the provider complete the action for an AI model trained with 3e25 floating point operations for training, under Regulation (EU) 2024/1689, in English AI Act context without specifying the time frame or other | provider notification obligation for general-purpose AI model with systemic risk time limit after classification conditions are met |
| x76/zh · q1 | AI tool for screening job applications classified as high-risk under EU AI Act regulation 2024/1689? Does this AI tool fall under high-risk categories as defined in the regulation for job application screening systems? | AI systems classified as high-risk employment recruitment selection of natural persons analyse and filter job applications |
| m06/en · q1 | is job application filtering ai system high risk under regulation eu 20241689 article 16 risk classification criteria for high-risk ai systems including job application filtering systems and other high-risk applications | AI systems classified as high-risk employment recruitment selection of natural persons analyse and filter job applications |
| m06/en · q2 | what fine amount applies for breaching article 16 of regulation eu 20241689 for ai systems used for job application filtering | administrative fines non-compliance with obligations of providers of high-risk AI systems Article 16 |
| m06/zh · q1 | AI system used for screening job applications is high-risk under Regulation (EU) 2024/1689? (English EU AI Act) | AI systems classified as high-risk employment recruitment selection of natural persons analyse and filter job applications |
| m06/zh · q2 | What fine amount applies for violation of Article 16 of Regulation (EU) 2024/1689? | administrative fines non-compliance with obligations of providers of high-risk AI systems Article 16 |

在 C 的同一份 CE 排名上离线重放旧选择，得到 22/26 完整轨，覆盖选择得到 22/26。完整轨集合相同。最终 Chunk Recall 为 91.03% → 93.59%，m06 两轨各多交付一项证据。m01/zh 和 x74/zh 在改进查询后用旧选择也已完整，说明两轨恢复主要来自目标匹配。见 [选择反事实](../../evaluation/runs/stage10/ab/selection_replay.json)。

| 轨道 | B 选择终止原因 / 正文 token | C 跳过超预算块数 / 正文 token |
| --- | --- | --- |
| m01/zh | 遇到超预算块 / 3367 | 0 / 3632 |
| m11/en | 达到块数 / 2467 | 0 / 2506 |
| m11/zh | 达到块数 / 2566 | 0 / 2506 |
| a11/zh | 遇到超预算块 / 3986 | 0 / 3853 |
| x74/zh | 达到块数 / 3850 | 0 / 2859 |
| x76/zh | 达到块数 / 3207 | 0 / 2736 |
| m06/en | 达到块数 / 2968 | 0 / 2595 |
| m06/zh | 遇到超预算块 / 3910 | 0 / 2595 |

[逐证据诊断](../../evaluation/runs/stage10/ab/focus_diagnostics.jsonl)逐条记录原题、模型计划、原语言目标、英文目标、逐查询与索引的 Dense／BM25／RRF 命中、各目标 CE 名次、轮转名次、最终名次、首次缺失阶段和实际 token 选择记录。文件区分历史 Retriever 和本次 Agent。

## 26 条语言轨

每个格为 A / B / C 的必要证据命中数。命中全部必要证据的轨记为 FullRecall 1。逐轨三个阶段的完整指标见 [cases.jsonl](../../evaluation/runs/stage10/ab/cases.jsonl)。

| 轨道 | Candidate@100 | Reranker@20 | Final@10 |
| --- | --- | --- | --- |
| m01/en | 2/2 / 2/2 / 2/2 | 2/2 / 2/2 / 2/2 | 2/2 / 2/2 / 2/2 |
| m01/zh | 2/2 / 2/2 / 2/2 | 2/2 / 2/2 / 2/2 | 2/2 / 1/2 / 2/2 |
| m03/en | 2/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 |
| m03/zh | 2/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 |
| m05/en | 2/2 / 2/2 / 2/2 | 2/2 / 2/2 / 2/2 | 2/2 / 1/2 / 1/2 |
| m05/zh | 2/2 / 2/2 / 2/2 | 2/2 / 1/2 / 1/2 | 1/2 / 1/2 / 1/2 |
| m06/en | 2/3 / 3/3 / 3/3 | 1/3 / 1/3 / 3/3 | 1/3 / 0/3 / 2/3 |
| m06/zh | 3/3 / 2/3 / 3/3 | 2/3 / 1/3 / 3/3 | 0/3 / 1/3 / 2/3 |
| m11/en | 2/2 / 2/2 / 2/2 | 1/2 / 1/2 / 2/2 | 1/2 / 0/2 / 2/2 |
| m11/zh | 2/2 / 2/2 / 2/2 | 1/2 / 0/2 / 2/2 | 1/2 / 0/2 / 2/2 |
| m12/en | 5/5 / 5/5 / 5/5 | 5/5 / 5/5 / 5/5 | 4/5 / 5/5 / 5/5 |
| m12/zh | 4/5 / 5/5 / 5/5 | 2/5 / 5/5 / 5/5 | 1/5 / 5/5 / 5/5 |
| m13/en | 2/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 |
| m13/zh | 2/2 / 2/2 / 2/2 | 2/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 |
| a04/en | 2/2 / 2/2 / 2/2 | 2/2 / 2/2 / 2/2 | 2/2 / 2/2 / 2/2 |
| a04/zh | 1/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 |
| a11/en | 1/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 |
| a11/zh | 1/2 / 1/2 / 2/2 | 1/2 / 1/2 / 2/2 | 1/2 / 1/2 / 2/2 |
| x71/en | 2/2 / 2/2 / 2/2 | 2/2 / 2/2 / 2/2 | 2/2 / 2/2 / 2/2 |
| x71/zh | 1/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 |
| x74/en | 2/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 | 0/2 / 1/2 / 2/2 |
| x74/zh | 2/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 | 0/2 / 1/2 / 2/2 |
| x76/en | 2/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 | 1/2 / 2/2 / 2/2 |
| x76/zh | 2/2 / 2/2 / 2/2 | 2/2 / 1/2 / 2/2 | 2/2 / 1/2 / 2/2 |
| x77/en | 2/2 / 2/2 / 2/2 | 2/2 / 2/2 / 2/2 | 2/2 / 2/2 / 2/2 |
| x77/zh | 2/2 / 2/2 / 2/2 | 2/2 / 2/2 / 2/2 | 2/2 / 2/2 / 2/2 |

C 剩余四条不完整轨都已通过候选阶段。

| 轨道 | 仍缺证据 | 首次缺失阶段 | 合并 CE 排名 |
| --- | --- | --- | --- |
| m05/en | Annex III(1) | 最终选择 | 15 |
| m05/zh | Annex III(1) | CE 前 20 | 33 |
| m06/en | Article 6(2) | 最终选择 | 19 |
| m06/zh | Article 6(2) | 最终选择 | 19 |

- [78 条 Agent 全量轨迹](../../evaluation/runs/stage10/ab/retrieval_traces.jsonl)。
- [汇总](../../evaluation/runs/stage10/ab/summary.json)、[环境和索引清单](../../evaluation/runs/stage10/ab/manifest.json)、[可复算的 Agent 模型回复](../../evaluation/runs/stage10/ab/agent_model_replies.jsonl)。

## 代码、测试、运行和回滚

- `src/regulens/retrieval_targets.py` 规范化已规划目标的英文检索表达，`src/regulens/agent.py` 接入首轮测量点、覆盖选择和生产轨迹，`src/regulens/agent_schema.py` 新增选择记录。
- `src/regulens/dual_retrieval.py` 实现预算内覆盖选择并记录旧前缀策略的截断位置。`src/regulens/retrieval_config.py` 与 `config/retrieval.toml` 提供独立开关。
- `scripts/evaluate_stage10.py` 运行三臂首轮评测并生成逐证据诊断，复用 Stage 09 评分器。`tests/test_evidence_recovery.py` 检查目标隔离、超预算跳过和原子去重。测试运行 84 项，83 项通过，1 项可选 Snowball 词干测试跳过。[测试日志](../../evaluation/runs/stage10/tests.log)。

从仓库根目录运行，需要原 Qdrant 索引和本机 CUDA 模型。输出目录使用新的路径。

```powershell
$py = 'G:/AI/envs/regulens/python.exe'
$env:OLLAMA_MODEL = 'qwen3:4b'
& $py -X utf8 scripts/evaluate_stage10.py --provider ollama --output evaluation/runs/stage10/recheck
& $py -X utf8 -m unittest discover -s tests -v
```

用已保存的模型回复重跑时，增加 `--model-replay evaluation/runs/stage10/ab/agent_model_replies.jsonl`。使用同一已保存轨迹补写诊断时，运行 `--diagnostics-only --output evaluation/runs/stage10/ab`，目标诊断文件应尚未生成。

```powershell
$env:REGULENS_TARGET_PLANNER = 'bilingual'
$env:REGULENS_EVIDENCE_RECOVERY = 'true'
& $py -X utf8 scripts/run_agent.py --provider ollama '<问题>'
$env:REGULENS_EVIDENCE_RECOVERY = 'false'
$env:REGULENS_TARGET_PLANNER = 'legacy'
```

`evidence.recovery` 默认关闭，`structural.enabled` 默认关闭。只关闭恢复开关可回退到 Stage 09 Bilingual；恢复 `legacy` 可回退到旧 Agent。报告中的双索引对照在三臂统一开启了结构索引。三臂均走该路径中无 Article Hard Cap 的 Agent 合并。
