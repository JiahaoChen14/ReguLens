# ReguLens 第一轮多跳逐题诊断

26 条语言轨均已核对 Gold 在活动 SQLite、JSONL、BM25 和隔离 Qdrant 副本中的成员资格。Dense 为补测全库精确排名与余弦，BM25 为完整正匹配排名与分数。RRF、CE 名次取历史每路 K=20，中文使用 B 词表。∅ 表示该阶段无候选。完整分数、每路前 10/20/30、Dense 前 50/100、Gold 英文正文、词项和执行参数见 [逐题证据](diagnosis.json)。

## 原题与证据轨迹

| 题 / 语言 | 原题 | Gold 引用组 | Dense 名次/余弦 | BM25 名次/分数 | RRF | CE | R1/R2/R3/R4 满召回 @10 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| m01/en | A hospital deploys an emotion recognition system on patients for medical reasons. Is that prohibited, and does it have to tell the patients anything? | art_5(1)(f) · art_50(3) | 5/0.5674 · 3/0.5868 | 2/19.48 · 5/18.35 | 2 · 3 | 2 · 3 | 1/1/1/1 |
| m01/zh | 医院出于医疗原因对患者部署情绪识别系统。这是否被禁止？医院是否须向患者告知任何事项？ | art_5(1)(f) · art_50(3) | 3/0.5688 · 1/0.5970 | 8/8.89 · 3/12.82 | 2 · 1 | 2 · 3 | 1/1/1/1 |
| m03/en | A general-purpose AI model was trained with 10^26 floating point operations and is released under a free and open-source licence. Does the open-source exemption in Article 53(2) relieve its provider of the technical documentation obligations? | art_51(2) · art_53(2) | 27/0.5798 · 1/0.7289 | 10/36.19 · 1/64.88 | 16 · 1 | 24 · 1 | 0/1/0/0 |
| m03/zh | 某通用 AI 模型用 10^26 次浮点运算完成训练，并以自由及开源许可证发布。第 53 条第 2 款的开源豁免是否免除其提供者的技术文档义务？ | art_51(2) · art_53(2) | 16/0.5633 · 1/0.6758 | 51/9.52 · 1/33.40 | 26 · 1 | 30 · 1 | 0/0/0/0 |
| m05/en | Real-time remote biometric identification in public spaces for law enforcement is restricted by Article 5. Are remote biometric identification systems also classified as high-risk? | art_5(1)(h) · anx_III(1)(a) | 2/0.7474 · 5/0.7278 | 15/32.63 · 22/21.82 | 5 · 18 | 5 · 8 | 1/0/0/1 |
| m05/zh | 执法时在公共场所进行实时远程生物特征识别受到第 5 条限制。远程生物特征识别系统是否也被归为高风险？ | art_5(1)(h) · anx_III(1)(a) | 2/0.6598 · 7/0.6398 | 11/30.69 · 24/15.70 | 3 · 17 | 3 · 17 | 1/0/0/0 |
| m06/en | An AI system is used to filter job applications. Is it high-risk, and what fine would its provider face for breaching Article 16? | anx_III(4)(a) · art_6(2) · art_99(4)(a) | 17/0.6202 · 207/0.5557 · 643/0.4788 | 1/27.84 · 324/7.94 · 62/12.35 | 3 · ∅ · ∅ | 7 · ∅ · ∅ | 0/0/0/0 |
| m06/zh | 某 AI 系统用于筛选求职申请。它是否属于高风险？提供者违反第 16 条会面临什么罚款？ | anx_III(4)(a) · art_6(2) · art_99(4)(a) | 27/0.6183 · 157/0.5765 · 594/0.4960 | 451/3.90 · 192/6.75 · 18/13.74 | ∅ · ∅ · 34 | ∅ · ∅ · 29 | 0/0/0/0 |
| m11/en | What must a chatbot provider disclose to users, and what fine applies if it fails to? | art_50(1) · art_99(4)(g) | 2/0.5654 · 6/0.5468 | 412/1.66 · 206/3.56 | 4 · 11 | 6 · 5 | 1/0/0/1 |
| m11/zh | 聊天机器人提供者必须向用户披露什么？未履行义务时适用什么罚款？ | art_50(1) · art_99(4)(g) | 1/0.6061 · 27/0.5454 | 80/4.10 · 111/3.45 | 4 · ∅ | 2 · ∅ | 0/0/0/0 |
| m12/en | The prohibitions in Article 5 became applicable before the rest of the Regulation. From when, and what is the penalty for breaching them? | art_113(a) · art_99(3) · art_5(1) [196586b9, 95f345cd, eec8754d] | 8/0.5419 · 10/0.5337 · 311/0.4295, 93/0.4751, 62/0.4873 | 18/10.57 · 37/9.18 · 99/7.64, 140/7.11, 167/6.59 | 5 · 19 · ∅, ∅, ∅ | 8 · 2 · ∅, ∅, ∅ | 0/0/0/0 |
| m12/zh | 第 5 条的禁令早于该条例其余规定开始适用。它们自何时起适用，违反禁令会受到什么处罚？ | art_113(a) · art_99(3) · art_5(1) [196586b9, 95f345cd, eec8754d] | 3/0.5493 · 16/0.4958 · 230/0.4169, 103/0.4447, 107/0.4440 | 12/12.77 · 1/26.19 · 59/7.56, 110/5.60, 100/6.05 | 2 · 4 · ∅, ∅, ∅ | 2 · 4 · ∅, ∅, ∅ | 0/0/0/0 |
| m13/en | A provider established in the United States places a general-purpose AI model on the Union market. Does the Regulation apply to it, and what documentation must it maintain? | art_2(1)(a) · art_53(1)(a) · art_53(1)(b) | 2/0.7610 · 5/0.6990 · 5/0.6990 | 54/16.73 · 13/20.33 · 13/20.33 | 8 · 4 · 4 | 1 · 4 · 4 | 1/0/1/1 |
| m13/zh | 一家在美国设立的提供者将通用 AI 模型投放欧盟市场。该条例是否适用于该提供者？其必须保存哪些文档？ | art_2(1)(a) · art_53(1)(a) · art_53(1)(b) | 2/0.6572 · 4/0.6397 · 4/0.6397 | 380/0.64 · 95/4.13 · 95/4.13 | 6 · 8 · 8 | 3 · 4 · 4 | 1/0/1/1 |
| a04/en | From when does the prohibition on AI systems that generate non-consensual intimate images of identifiable people apply? | art_5(1)(ba) · art_113(a) | 1/0.6429 · 238/0.4856 | 1/23.76 · 31/9.31 | 1 · ∅ | 2 · ∅ | 0/0/0/0 |
| a04/zh | 对生成可识别个人未经同意的私密图像的 AI 系统的禁令，自何时起适用？ | art_5(1)(ba) · art_113(a) | 3/0.6226 · 287/0.4764 | 1/16.46 · 47/6.79 | 1 · ∅ | 2 · ∅ | 0/0/0/0 |
| a11/en | A small mid-cap enterprise provides an AI system for recruitment that is listed in Annex III. From when must it meet the high-risk requirements, and can it provide the Annex IV technical documentation in a simplified form? | art_113(c)(i) · art_11(1) | 452/0.5504 · 1/0.7544 | 131/15.63 · 2/48.78 | ∅ · 1 | ∅ · 1 | 0/0/0/0 |
| a11/zh | 一家小型中等规模企业提供附件 III 所列的招聘 AI 系统。该企业自何时起须满足高风险要求？能否以简化形式提供附件 IV 规定的技术文档？ | art_113(c)(i) · art_11(1) | 279/0.5644 · 1/0.7010 | 87/11.08 · 1/24.93 | ∅ · 1 | ∅ · 1 | 0/0/0/0 |
| x71/en | From when does the prohibition on AI systems that generate child sexual abuse material apply? | art_5(1)(bb) · art_113(a) | 41/0.5257 · 73/0.5050 | 29/8.45 · 21/9.22 | ∅ · ∅ | ∅ · ∅ | 0/0/0/0 |
| x71/zh | 对生成儿童性虐待材料的 AI 系统的禁令，自何时起适用？ | art_5(1)(bb) · art_113(a) | 43/0.5068 · 106/0.4796 | 335/1.92 · 8/6.79 | ∅ · 13 | ∅ · 2 | 0/0/0/0 |
| x74/en | A model was trained with 3 x 10^25 floating point operations. What must its provider do and how quickly? | art_51(2) · art_52(1) | 1/0.5258 · 13/0.4780 | 2/22.04 · 32/10.07 | 1 · 23 | 4 · 5 | 0/0/0/1 |
| x74/zh | 某模型的训练使用了 3 × 10^25 次浮点运算。其提供者必须做什么，须在多长时间内完成？ | art_51(2) · art_52(1) | 2/0.5224 · 5/0.4856 | 12/6.80 · 29/5.93 | 3 · 10 | 6 · 4 | 1/0/1/1 |
| x76/en | An employer starts using an AI tool that filters job applications. Is it high-risk, and who must the employer inform? | anx_III(4)(a) · art_26(7) | 5/0.6253 · 1/0.6755 | 2/17.95 · 1/18.31 | 2 · 1 | 13 · 1 | 1/1/1/0 |
| x76/zh | 雇主开始使用筛选求职申请的 AI 工具。它是否属于高风险？雇主必须通知谁？ | anx_III(4)(a) · art_26(7) | 12/0.6048 · 1/0.6546 | 339/3.71 · 2/9.18 | 21 · 1 | 24 · 1 | 0/0/0/0 |
| x77/en | Which obligations does an open-source general-purpose AI model without systemic risk escape? | art_53(2) · art_54(6) | 1/0.6867 · 3/0.6683 | 3/32.96 · 4/31.76 | 1 · 3 | 2 · 3 | 1/1/1/1 |
| x77/zh | 不具有系统性风险的开源通用 AI 模型可以免除哪些义务？ | art_53(2) · art_54(6) | 1/0.6616 · 2/0.6478 | 1/20.13 · 4/17.70 | 1 · 2 | 2 · 3 | 1/1/1/1 |

## 目标执行、合并与根因

D 计划及执行来自历史运行，子查询 Gold 排名来自第一轮 D 回放。r 表示调用轮次。D 三个值依次为并集 / 无 Cap / 生产规则，按完整组数表示。人工列是两个语言轨共享的同一套英文查询，显示子查询并集 / 固定预算合并完整组数。A–E 列为历史最终满召回。

| 题 / 语言 | D 依赖与执行 | D 每次调用 @10 完整组 | D 完整组数 | 人工完整组数 | A/B/C/D/E | 根因及逐题证据 |
| --- | --- | --- | --- | --- | --- | --- |
| m01/en | q1 r1 · q2 r1 | q1/r1 art_5(1)(f), art_50(3) · q2/r1 art_5(1)(f), art_50(3) | 2/2 · 2/2 · 2/2 | 2/2 · 2/2 | 1/1/1/1/1 | 两路命中，两目标都执行。 |
| m01/zh | q1 r1 · q2 r1 | q1/r1 art_5(1)(f), art_50(3) · q2/r1 art_5(1)(f), art_50(3) | 2/2 · 2/2 · 2/2 | 2/2 · 2/2 | 1/1/1/1/1 | 两路命中，两目标都执行。 |
| m03/en | q1 r1 | q1/r1 art_53(2) | 1/2 · 1/2 · 1/2 | 2/2 · 2/2 | 0/0/0/0/0 | 阈值组在池但两种排序均超预算。D 合为一问，只有豁免组。指数已展平。 |
| m03/zh | q1 r1 | q1/r1 art_53(2) | 1/2 · 1/2 · 1/2 | 2/2 · 2/2 | 0/0/0/0/0 | 阈值组在池但两种排序均超预算。D 合为一问，只有豁免组。指数已展平。 |
| m05/en | q1 r1 · q2 r1 | q1/r1 art_5(1)(h) · q2/r1 art_5(1)(h), anx_III(1)(a) | 2/2 · 1/2 · 2/2 | 2/2 · 1/2 | 1/1/1/1/1 | RRF 挤出附件，CE 恢复。D 的 Article Cap 保护附件。 |
| m05/zh | q1 r1 | q1/r1 art_5(1)(h) | 1/2 · 1/2 · 1/2 | 2/2 · 1/2 | 0/0/0/0/0 | Dense 的附件被融合挤出，CE 未恢复。D 合成一问，只交付第 5 条。 |
| m06/en | q1 r1 · q2←q1 r2 | q1/r1 anx_III(4)(a) · q2/r2 anx_III(4)(a) | 1/3 · 1/3 · 1/3 | 3/3 · 3/3 | 0/0/0/0/0 | 高风险总则和罚款在原题和 D 的池中均缺失。依赖解锁，罚款目标被误判已覆盖。 |
| m06/zh | q1 r1 · q2 r1 | q1/r1 ∅ · q2/r1 anx_III(4)(a) | 1/3 · 0/3 · 0/3 | 3/3 · 3/3 | 0/0/0/0/0 | 类别与总则在原题池外，罚款进池后超预算。D 只交付附件，并在合并截断时丢失。 |
| m11/en | q1 r1 · q2←q1 未执行 | q1/r1 art_50(1) | 1/2 · 1/2 · 1/2 | 2/2 · 2/2 | 0/0/0/0/0 | 原题 R4 完整。D 披露目标被评为 Unanswerable，罚款目标等待前置而未执行。 |
| m11/zh | q1 r1 · q2←q1 r2 | q1/r1 art_50(1) · q2/r2 art_50(1) | 1/2 · 1/2 · 1/2 | 2/2 · 2/2 | 0/0/0/0/0 | 原题罚款在池外。D 两目标执行，罚款从 RRF 1 掉到 CE 14，去掉原题后到 1。 |
| m12/en | q1 r1 · q2 r1 | q1/r1 art_113(a), art_99(3) · q2/r1 art_99(3) | 2/3 · 2/3 · 2/3 | 2/3 · 1/3 | 0/0/0/0/0 | D 找到日期和罚款，三片组成的禁令组在候选阶段缺片。 |
| m12/zh | q1 r1 · q2 r1 | q1/r1 art_113(a), art_99(3) · q2/r1 art_113(a), art_99(3) | 2/3 · 2/3 · 2/3 | 2/3 · 1/3 | 0/0/0/0/0 | D 找到日期和罚款，三片组成的禁令组在候选阶段缺片。 |
| m13/en | q1 r1 · q2←q1 r2 | q1/r1 art_2(1)(a), art_53(1)(a), art_53(1)(b) · q2/r2 art_2(1)(a), art_53(1)(a), art_53(1)(b) | 3/3 · 3/3 · 3/3 | 3/3 · 3/3 | 1/1/1/1/1 | 范围与文档目标都执行，依赖解锁。两个文档组共用一个 Chunk。 |
| m13/zh | q1 r1 · q2←q1 r2 | q1/r1 art_2(1)(a), art_53(1)(a), art_53(1)(b) · q2/r2 art_2(1)(a), art_53(1)(a), art_53(1)(b) | 3/3 · 3/3 · 3/3 | 3/3 · 3/3 | 0/1/1/1/1 | 范围与文档目标都执行，依赖解锁。两个文档组共用一个 Chunk。 |
| a04/en | q1 r1 | q1/r1 art_5(1)(ba) | 1/2 · 1/2 · 1/2 | 2/2 · 2/2 | 0/0/0/0/0 | 日期组池外。D 用一问检索，只交付禁止行为。 |
| a04/zh | q1 r1 | q1/r1 art_5(1)(ba) | 1/2 · 1/2 · 1/2 | 2/2 · 2/2 | 0/0/0/0/0 | 日期组池外。D 用一问检索，只交付禁止行为。 |
| a11/en | q1 r1 · q2 r1 | q1/r1 art_11(1) · q2/r1 art_11(1) | 1/2 · 1/2 · 1/2 | 2/2 · 2/2 | 0/0/0/0/0 | 适用日期组池外。两目标已执行，D 用技术文档证据覆盖日期目标。 |
| a11/zh | q1 r1,2 · q2 r1 | q1/r1 art_11(1) · q2/r1 art_11(1) · q1/r2 art_11(1) | 1/2 · 1/2 · 1/2 | 2/2 · 2/2 | 0/0/0/0/0 | 适用日期组池外。两目标已执行，D 用技术文档证据覆盖日期目标。 |
| x71/en | q1 r1 | q1/r1 art_5(1)(bb) | 1/2 · 1/2 · 1/2 | 2/2 · 1/2 | 0/0/0/0/0 | 原题两组均在每路 20 之外，扩到 30 后 R4 完整。D 只交付禁止行为。 |
| x71/zh | q1 r1 | q1/r1 art_5(1)(bb) | 1/2 · 1/2 · 1/2 | 2/2 · 1/2 | 0/0/0/0/0 | 原题缺禁止行为，D 反过来缺日期。固定图扩展能补原题的行为组。 |
| x74/en | q1 r1,2 · q2←q1 未执行 | q1/r1 ∅ · q1/r2 ∅ | 0/2 · 0/2 · 0/2 | 2/2 · 2/2 | 0/1/0/0/0 | 原题 R4 完整。D 计划出现 1:0^25，阈值未送达，期限查询等待前置而未执行。 |
| x74/zh | q1 r1 · q2←q1 r2 | q1/r1 ∅ · q2/r2 ∅ | 0/2 · 0/2 · 0/2 | 2/2 · 2/2 | 1/1/0/0/0 | 原题 R4 完整。D 两目标执行，子查询前 10 无 Gold，Coverage 均称已覆盖。 |
| x76/en | q1 r1 · q2←q1 r2 | q1/r1 anx_III(4)(a), art_26(7) · q2/r2 anx_III(4)(a), art_26(7) | 2/2 · 1/2 · 1/2 | 2/2 · 2/2 | 0/0/0/0/0 | 原题附件 CE 由 2 降到 13。D 两目标并集完整，最终轮转截掉附件。 |
| x76/zh | q1 r1 · q2←q1 r2 | q1/r1 art_26(7) · q2/r2 art_26(7) | 1/2 · 1/2 · 1/2 | 2/2 · 2/2 | 0/0/0/0/0 | 附件入池但两种排序均超预算。D 两目标执行，附件未进子查询前 10。 |
| x77/en | q1 r1 | q1/r1 art_53(2), art_54(6) | 2/2 · 2/2 · 2/2 | 2/2 · 2/2 | 1/1/1/1/1 | 一个查询找齐两种豁免。 |
| x77/zh | q1 r1 | q1/r1 art_53(2), art_54(6) | 2/2 · 2/2 · 2/2 | 2/2 · 2/2 | 1/1/1/1/1 | 一个查询找齐两种豁免。 |
