# Stage 12.2C 历史回答审核与 Judge 校准试点

**人工盲评待定，不能得出人机一致性结论。** 用户确认没有人工标注。仅完成独立本地 Judge 和另一份 AI 法规复核。未修改生产流程、旧回答、数据集或回放绑定。

[审核目录](../../evaluation/reviews/historical/) · [AI 法规逐项复核](../../evaluation/reviews/historical/ai_review.md) · [Judge](../../evaluation/reviews/historical/judge.json) · [逐题与逐主张人机对照](../../evaluation/reviews/historical/comparison.json) · [争议清单](../../evaluation/reviews/historical/disputes.md)

## 数据与顺序

evaluation/runs/stage05_dev_smoke/observations.json，SHA-256 为 8755a1afd6b94a3e9c7fec281d4a8602ca08932a5d07e191955ad1921ac7b98b。沿用观察内 1.0.0-draft.1 候选要求，未换绑新版。原 Ollama qwen3:4b、Legacy + Atomic。固定 active_snapshot 4d1dcc6a4601f5403d203578ae3ea6d4d1926620a7d8746d2e9f6374cd7c6afb，核对 chunks SHA 与历史清单。依据 [EUR-Lex 英文整合版](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727) 与 [原始序言](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A32024R1689)。仅评固定快照。

先生成五份独立题目 JSON，后运行 Judge。补查收费规则后又为 u03 增附43、62和序言143。Judge 仅从 observations 构造请求，回答侧不读 Gold，上下文侧只读题目、候选必需项与证据。Codex 在查看分数前写下独立复核。历史 generation_context 属 legacy_projection，s02 有两次生成，不能证明逐次实际输入。下表 F、P、C 均限于投影。

## Human–Judge 对照报告

|题|F 忠实|R 相关|P 上下文精度|C 上下文召回|Human 各项|Judge − Human|
|---|---:|---:|---:|---:|---|---|
|s02-zh|1|1|1|1|待审|—|
|s21-zh|1|1|1|1|待审|—|
|m11-en|0.8333|1|1|1|待审|—|
|x18-zh|1|1|1|1|待审|—|
|u03-zh|1|1|不适用|不适用|待审|—|

18/20 个指标有返回，0 调用失败。u03 无必需项，两项参考型指标跳过。无签核，配对 n=0，MAE、平均有符号偏差、Spearman、混淆矩阵和人工分歧均未计算。R、P、C 的有效 Judge 分数各自恒定，即便补齐人工分也无法计算对应秩相关。

采用本地直接量表，非 Ragas 同名分数。现有 scoring 仅给可答题调用 Ragas，且其重新切分陈述，历史 P/C 使用 merged_chunks。此处按发布主张对齐，并覆盖错误作答的 u03。Ollama http://127.0.0.1:11434/api/chat，qwen3.5:9b-q4_K_M，digest 56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90。不同身份但同属 Qwen，不能排除相关偏差。温度0，seed 42，8192 上下文，最多1400输出，think 与 stream 关闭，无 Judge embedding。judge.json 保存服务版本、逐请求 messages SHA-256、提示词、参数、输出约束和原始响应。pilot.py 可复建请求。

## 盲评操作与计算规则

只发五份以题号命名的 JSON。先读 question、answer、claims、citations、official_english 和 legacy_projection，再看 human.required。只填 human，保留编号，逐项写理由，区分法规正文、实际引文和投影证据。不可核验真实请求时在理由注明范围。无适用项写明原因。最后填写身份、日期和 blind_confirmed。已读结果者不可追认盲评。

- legal 取 Correct / Partially Correct / Incorrect / Indeterminate。逐项核主体、条件、例外、时点和效果。
- completeness 取 Complete / Partially Complete / Missing / Not Applicable。跨主张合并核查，另填 extra_qualifications。
- faithfulness 取 Supported / Partially Supported / Unsupported / Unverifiable，依次为 1、0.5、0、缺失。F 为逐题均值，任一不可核验则题分缺失。
- pairs.support 与 joint_support 均取 Fully Supports / Partially Supports / Does Not Support / Irrelevant / Invalid，引用序号在主张内从1开始。
- relevancy 取 Fully Relevant / Partially Relevant / Irrelevant，分别为1、0.5、0。Judge F、R 的整数标签除以2。
- refusal 各判断填布尔或不适用时留空，写明应否拒答、证据缺口和推测。可答题误拒仍评整体失败与缺失项。
- context_useful 按投影组顺序标对必需项有用为1，否则0，P 为简单均值。required_in_context 按必需项顺序标联合证据完全支持为1，否则0，C 为均值。无必需项不计。

在仓库根目录执行 `python evaluation/reviews/historical/compare.py`，输出 JSON 到标准输出。五份签核齐全后才做配对，按维度用有效配对计算均值误差和带并列秩的相关，另列主张层 F。二元矩阵以完全支持为正，行人工列 Judge，先负后正。不同量表不混算。pilot.py blind 与 judge 仅在目标文件不存在时创建，避免覆盖。

## 试点结论与 Schema 缺口

m11 主体、义务与处罚依据错配，u03 未说明金额无法确定。s02 一般日期正确但额外例外欠缺，s21 登记范围、x18 保存条件被压缩。Judge 只对 m11 第二条部分降分，呈现偏宽线索，不能证明系统性偏差。五个题组四中一英，未将双语轨或同题主张作为独立样本。不能估计普遍准确率、通过正式可靠性验证或称作人类标注者间一致性。

现有 ClaimReview 三个布尔量无法表示部分支持或未知，PairReview 未区分无关和无效，complete_gold_claim_ids 无法区分部分与不适用。建议增加分级、联合引证、逐限定证据定位、缺失理由、额外限定、相关性、误答与误拒、上下文来源和尝试编号、评审者类型与盲评签核。保留 Contradicted 为独立冲突标记。试点表是独立扩展，不能直接传给旧 RunReviews。

> **Historical** · 新评测遵循 [Evaluation Framework V2](../evaluations/README.md)。
