# 第一阶段交接 · 法律位置解析与继承

2026-12-12。输入为 [四轮 Dev 对比](../../evaluation/runs/baseline_20261212_202731_461216/codex/comparison.md) 和四轮已存档的生成轨迹。仅完成任务一。快照为 `34dbf33dcef86e05cc3daaaff35906fde12a0a9f9bbaa25c83a4334d956e1090`。

## 故障和改动

- x78 两次草稿从第 99 条第 6a 款转述至第 4、5 款，中间有描述性文字。旧解析只继承紧邻的列表，丢掉这两款的条号。更危险的是，无条号的相对款能直接匹配任意同号款。
- [位置解析](../../src/regulens/verifier_locations.py) 在归一化副本上识别中英文层级、并列、范围、逆序归属和外部文书。保留原文。主张中的简写用同一分句唯一的条号，句末、分号、附件等隔断继承。多条竞争时不猜。整条主张只有相对款时，只有全部附引一致指向同一条才使用该条，仍需逐款匹配。原文中的相对引用使用各自出处，显式归属优先。范围逐项检查，不支持的深层结构若被识别则保留未解析状态。
- 第 3 条按现行知识库结构使用 definition。字母项必须在实际摘录内出现且在原块中确为列举标记。附件数字点与字母子项分别核验。外部文书保留身份，不能借用内部同号条款。
- [检索](../../src/regulens/agent_retrieval.py)、agent_schema、retrieval_targets、[核验](../../src/regulens/agent_verifier.py) 和 agent_recovery 共用解析结果。问题中的无归属款可保留为检索提示，不能证明已覆盖。核验从已校验的快照记录读取细分坐标。跨引仍需逐字摘录明确提及，并由原有独立核验判为 relation_only 且 supported 才可能通过。未新增工具、节点、调用阶段或提示词。

## 验证

在项目根目录运行以下 PowerShell 命令。77 项全部通过，包含 [位置单测](../../tests/test_verifier_locations.py)、[轨迹回放](../../tests/test_location_history.py) 和原有恢复、证据管理、检索等回归。test_agent 的一项旧期望改为连续并列款继承前条。

```powershell
$env:PYTHONPATH = 'src;tests'
& 'G:\AI\envs\regulens\python.exe' -X utf8 -m unittest test_verifier_locations test_location_history test_evidence_recovery test_structural_retrieval test_agent test_agent_recovery test_recovery_history test_answer_focus test_evidence_management test_bilingual_targets
```

逐轮读取 28 道 Dev 可答题的 generate 事件，包含重复尝试。分母为实际生成主张数，未生成的事件不入分母。修改前以工作区旧版 _check_locations 实测，修改后使用 verify_claims，按当轮发送别名和摘录核对原子块、原文与快照坐标。下表只计 unmatched_claim_locations 非空的主张。

| 运行后缀 | 主张 | 修改前位置未匹配 | 修改后位置未匹配 |
|---|---:|---|---|
| 171252_807682 | 51 | 0 | 0 |
| 175801_593305 | 41 | 1，x50 | 1，x50 |
| 195319_133484 | 51 | 6，a10、s17、x54 各 2 | 0 |
| 202731_461216 | 32 | 2，x78 | 0 |

- x78 两轮都把第 5 条关联到第 1 份引文，第 99 条第 4、5 款关联到第 2 份引文，第 3 款有直接依据。a09、a10、s21 最新草稿也都进入语义核验。旧轮实验失败与当前代码回放是两个口径，a09、s21 修改前已能匹配。
- 新版 Pro 的 x78 两轮、a09、a10、s21 共 5 份草稿各在内存中改错一处条号或款号，全部在语义核验前被拒。旧 Pro x50 缺少完整 (a) 至 (d) 列举，仍被拒。另测了跨条同款、错定义、错子项、错外部文书、范围缺项和截取原文内部标记等风险。
- 语义核验替身固定否决，只观察入口与载荷。未重新生成、重新评分或推断正确完整率。没有运行 Dev Baseline、访问 Locked Test、改写历史实验、Benchmark 或 Judge。

## 风险与后续

仅支持已覆盖的法律书写形式。非标准缩写可能漏识别，跨句省略、复杂嵌套并列可能被保守拦截。单一附引来源只提供相对位置的解释，不能证明主张适用该条。Definition 映射依赖当前法规结构。此次未验证新检索提示对在线选证和生成分布的影响。

下一阶段需独立处理条件归属。s08 即使定位到第 3 条定义 49(b)，也可能把限定套到错误的并列分支。x03 定位到第 6 条第 1 款 (b) 不代表已表达健康安全限定。x78 末轮 Coverage 理由反转和 a09 是否越过跨引陈述目标义务仍要单独检查。保留 x18、x19、a08 的完整限定作为对照。任务二与任务三均未开始。
