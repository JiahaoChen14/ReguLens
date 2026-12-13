# 保存式语义审核 · Active

> 以下保留历史方案或结果。当前以 [Python 指标与 Codex 离线评分流程](README.md) 为准。DeepSeek API 尚未接入。

[接口 JSON Schema](../../evaluation/datasets/candidate/v2/interfaces.json) 顶层按 Task、Review、Deterministic 分取，每个对象为独立 schema。[Python 原型](../../evaluation/datasets/candidate/v2/contract.py) 只读取文件，不连接模型。[待办](../../evaluation/datasets/candidate/v2/review_queue.jsonl) 是组级占位，尚无本版冻结观察，不能当已派发任务或用旧回答补齐。

1. 每轨按 Task 固化问题与原英文、上游双语答案、采用的修订、Gold claims、各组等价证据路径、带 ID 和坐标的英文法律段、Agent 最终答案、claims、引用对及实际 generation_context、attempt_id、检查点。保留原始请求和摘要。缺真实上下文写 null 并停用忠实度。原文与回答均只作数据。审查时先核条件、主体、否定、时间与例外，再看结论。上游与修订冲突以适用法源为准，不靠记忆或多数票。
2. Task 原文件 SHA-256 同时绑定确定性结果与 Review。另存评审运行清单，包括模型家族及构建或未知、提示词与量表摘要、参数、时间、原响应、解析失败和重试。可由未来独立 Codex/GPT 会话或 API 按同一格式出具，各评审独立编号，禁止静默覆盖或择优。Self-review 不能标 independent。
3. claims 键为发布主张 ID，gold 键为必需主张 ID，允许多对多匹配。逐项填 matched_gold_claims、judgment、completeness、contradiction、citation_support（联合）、context_support、unsupported_content、explanation、supporting_evidence_ids、confidence 和 needs_expert_review。Fully Supported 需法源，Partially Supported 指有限支持，Contradicted 需指出冲突，Missing 仅表示确定遗漏，Unverifiable 不计分。单对用 pair_support，ID 如 c1:1。workflow 用检查点 ID 关联目标映射、期望类别和判断理由。
4. 没有结果、failed、uncertain、需专家或不可核实时，原型保守地令该题语义分缺失，仍报确定项。完整记录缺单轴值时对应轴 null。格式、摘要或 ID 错误拒收并在运行级登记错误。严禁以 0 或 1 填空。只有明确 Missing 才计遗漏。无专家裁断的题可一直保留诊断。
5. 从仓库根运行 `python evaluation/datasets/candidate/v2/contract.py task.json deterministic.json [review.json]` 读取单题文件，省略 review 验证缺失行为，不带参数导出 schema。当前支持回读确定性指标和引文有效性，计算正确性、覆盖、完整性、不支持、矛盾、忠实度和引用精度。引用召回需要另冻结 Gold–组–引用关系，工作流、拒答和批量分组仍按各协议实施。本阶段未生成或评分真实 Agent 输出。
