# Agent Workflow · Active

按 observation → execution_trace 的节点访问序号、轮次和目标 ID 连接计划、候选、覆盖、改写、扩展和核验。保存每次决策前可见的信息。缺少节点输入或独立标签记 unavailable，禁止从最终答案推断节点行为。

|指标|计量|
|---|---|
|Planning Coverage|语义一对一匹配的 Gold 目标 / 必需目标。另报多拆数量。|
|Dependency Accuracy|映射后方向正确的依赖边 / 预测与 Gold 边的并集。双方无边单列，不造满分。|
|Evidence Sufficiency Accuracy|证据充分性分类正确的目标检查点 / 已复核检查点。用充分、部分、缺失、冲突、不可答。|
|False Covered Rate|误称充分的检查点 / 独立复核非充分检查点。|
|Corrective Retrieval Trigger Accuracy|是否进入 correct 与应否纠错相符的决策点 / 可判定决策点。预标注须考虑证据缺口、语料可答性、剩余预算和可行改写。|
|Corrective Retrieval Success|执行 correct→retrieve 前缺组、后补齐的边 / 执行前缺组的实际新检索边。缓存复用和沿引用扩展另记。|
|Verification Accuracy|核验放行或驳回与独立支持判断相符的主张尝试 / 可复核主张尝试，包含未发布尝试。|
|Evidence Recovery Gain|同一纠错边后减前的必需组覆盖率，保留负值。选择器消融另用同一候选与排名下新旧选择之差。|

目标语义、独立充分性、应触发与核验真值需独立复核。已冻结的映射、事件、边和证据路径由 Python 计数。生产 verifier 和 coverage 只作预测。
