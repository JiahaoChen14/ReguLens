# 证据适用范围与补检回归（2026-12-13）

## 复现范围

依据[基线对照](../../evaluation/runs/baseline_20261212_224705_134027/codex/comparison.md)和两轮 Dev 观察，回放首次 retrieve 的原始 hits。只重算选择和关系，未把旧模型的判断当作新投票。

| 问题 | Flash / Pro 关键候选原排名 | 旧首轮 | 新首轮 |
|---|---|---|---|
| a08 | 6(1b) 排 7 / 17 | 两轮都只见 1a，靠 cross 才补回 1b | 两轮都能同时审阅 1a、1b |
| a10 | 99(6a) 排 4 / 3 | Flash 未选中 6a | 两轮都有 4、5、6a，4 和 5 落在列举范围内 |
| x78 | 99(3) 排 2 / 2，6a 排 4 / 4 | 两轮均有证据，但对排除适用的理解有误 | 两轮都得到第 3 款在列举范围外的关系 |

Stage 10 C 的合并先执行无条数上限的 round_robin，然后 select_covered_evidence 将目标内排名乘以目标及条文已入选数对应的因子。a10 的第 4 个同条候选因多样性排序落选。旧路径的 article_cap 不参与这一轮选择。没有扩大 top_k、正文预算或重写次数。

## 如何查轨迹

- retrieve / cross 的 evidence_selection 中，rule_links 使用原块 ID，记录一般款、特别款、回指集合和适用关系。recovered_candidates 表示本轮常规选择落选、重新选择入选的候选，unavailable_candidates 表示仍未进入的候选。已有支持优先，恢复后仍须过 Grade。全局规划回退也可复用已有候选。
- coverage_inputs 中仅使用本轮可见别名。单一主体的罚款比较在双方均获相关性认可时收窄比较范围。已识别的比较缺一方时禁止直接判足。不会把 Missing 或 Partially Covered 自动改为 Covered。生成根据实际发送摘录重算范围，不复用 Coverage 理由。核验请求含 scope_question 时，模型输出格式要求给出范围判定，未给、含混或越界仍不能通过。
- correct 的 rewrite_decisions 记录尝试过的字段、文本和原因。non_english、new_location、new_number、actor_mismatch、duplicate 均不入队，queued 仅表示排队。global_fallback 表示没有可改写的双语目标。旧轨迹未保存原文，无法反推具体拒绝原因。
- 核对下一步 retrieve 的 retriever_invocations、retrieval_cache_hits 和 new_selected_atoms。新增原子相对上一次选择计算，不等于首次召回，也不代表已经获支持。有效补检统计沿用原有真实执行边。候选恢复、跨引和缓存不计作新补检。

## 验证和边界

[本机 Dev 五题结果](../../evaluation/runs/baseline_20261213_094200_238909/codex/python/summary.md)使用 Stage 10 C、策略 E、Qwen3.5-9B。每题一次检索。a08、a10、s17、x78 均一次生成通过内部核验，首选、末选、生成全召回均为 4/4，程序核验引用 8/8。u01 停在证据不足。a10 的目标规划退回全局检索，首轮已有 6a。a08 和 s17 在选择时各恢复一个候选。x78 引用了 99(3) 和 99(6a)，给出取高和排除取低的理由。其“前一年”可更精确表述为“上一财务年度”。

运行 `python -m unittest discover -s tests -v`，170 项中 169 项通过，Stage 06 缺少可选 snowballstemmer，跳过 1 项。新增测试覆盖历史轨迹、主体错配、全局回退、无效指针、条件证据缺失、改写备选真实进入检索节点和重复终止。

这里没有正式语义评分或全量 Dev 结论。五题最终实跑未触发新补检，补检收益仍待更大样本验证。显式特殊规则仅覆盖能识别的英文句式及有限的中英文主体和事实表达。涉及多个主体、复杂并列问题、未进入候选池的条款或误判为不相关的证据，仍可能需要跨引或补检。
