# Candidate V2 · Active

[2.0.0-candidate.1](../../evaluation/datasets/candidate/v2/candidate.jsonl) 每组一行，[tracks](../../evaluation/datasets/candidate/v2/tracks.jsonl) 每轨一行。所有 formal=false。建议套件按上游答案的保守审查分桶，修订尚未晋级。候选覆盖全来源，正式成绩只使用新发行版明确放行的子集。

|套件|组|Dev / Test|用途|
|---|---:|---|---|
|Core|40|19 / 21|qa_set 18、extended 22。单独衡量现行规则。|
|Amendment|26|13 / 13|amended 11 为固定子表，extended 的 new_in_2026 13 和 s15/m12 两个修复题各自另报。15 组 C，其余先审核。|
|Historical|1|0 / 1|m04 原答。另用[历史视图](../../evaluation/datasets/candidate/v2/history.jsonl)关联 s15、m12 原答，共三组，均 2024-07-12，不加到总组数。|
|Unanswerable|10|6 / 4|u01/05/08 其他法规，u02/03/04/07/09/10/11 外部资料。拒绝无法确定的值，按题允许说明可答背景。|
|Diagnostic|46|15 / 31|原答案需修、题意未定或部分可答的其余题。含 u06 和 u12，后者第40(1)规定公报引用机制，不能编造标准号。|

- 原30组保持划分。现有46行通过 existing 标识，新增200行仅在候选层。新增组按主题提议，日期禁令与 s15 同 Test，企业限额与 m11 同 Dev。a01–04、a11 Test，a05–10 Dev。历史、修订、译文和近重复题须按同源绑定，运行前再检查跨集必要证据与近重复泄漏。原来已曝光的案例单列，不能调参后宣称为未见题。
- C 只表示原答对所问结论可用。s21 等列入 Core 仍须使用审过的额外限定。s06、x16 等虽然旧中文已有补正，原英文缺条件，双语候选暂在 Diagnostic。m04 的现行建议只供后续新增版本。历史比较须有匹配的 2024 检索快照，禁用现行结果冒充历史成绩。
- 发布前冻结每题所用答案层、适用前提、拒答策略（answer / bounded / refuse）、原子主张、所需证据与可替代路径、目标和依赖、轨道、版本、语料及摘要。争点未解留诊断；不得把 AI 自审填入旧签核字段。新建版本和清单，保留旧 digest 与变更理由。禁止覆盖 draft.2、draft.3、旧 Test 或向旧观察静默换标。V2 非旧 CLI 的直接输入。
