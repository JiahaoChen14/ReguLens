# Stage 11 项目收尾

> **Historical** · 新评测遵循 [Evaluation Framework V2](../evaluations/README.md)。

本阶段整理项目入口、架构、操作和实验索引，并复算已完成的 Stage 10。生产配置继续使用 Legacy Agent 和 Atomic Index。Stage 10 的恢复配置独立保留，供冻结复算和按需演示。

## 整理前后

```text
整理前
README.md
README_CELLAR_ADDENDUM.md
docs/
  handoffs/                    Stage 01–05、08–10
  evaluations/                 历史评测协议和报告
  retriever_round1_report.md   第一轮检索消融
evaluation/runs/
  rag_stage06/report.md
  external_rag_benchmark/report.md
  external_rag_benchmark/architecture_comparison.md
  stage08/、stage09/、stage10/ 等原始运行目录

整理后
README.md                     项目简介和文档导航
docs/
  README.md                   文档总入口
  project_overview.md         项目范围、语料与功能状态
  architecture.md             数据、检索、Agent 与引文架构
  experiments.md              Stage 01–10 结论和原报告索引
  setup_and_usage.md          日常运行、开关、回滚和 Stage 10 冻结复算
  reproducibility/stage_10.json
  handoffs/stage_11.md
evaluation/runs/
  既有目录原址保留
  stage11/verification/       此次验证日志和复算核对记录
```

| 内容 | 整合方式 |
| --- | --- |
| 旧 README 的语料和读取说明 | 迁入 [项目总览](../project_overview.md) 与 [环境和使用](../setup_and_usage.md)，根 README 保留摘要和导航。 |
| 第一轮消融、Stage 06、Stage 07 | [实验历程](../experiments.md) 提炼结论，链接原始报告、架构比较、清单与输入。原报告留在原路径。 |
| Stage 08–10 的决策、坏例和逐题证据 | 原交接及运行目录留存，实验总览分别标记各阶段的入口、预算和指标。 |
| 旧操作引用 | 修正 CELLAR 补遗中已失效的补丁路径，以及早期交接中执行命令使用的旧 checkout 路径。 |
| Stage 10 复现信息 | 以 [环境与使用](../setup_and_usage.md#stage-10-replay) 为当前操作入口，以 [机器可读快照](../reproducibility/stage_10.json) 保存清单、哈希、版本、配置和测试。 |

## Stage 10 冻结配置

| 项目 | 实验恢复臂 C | 当前生产默认 |
| --- | --- | --- |
| 规划 | `target_planner.mode = "bilingual"` | `"legacy"` |
| 证据恢复 | `evidence.recovery = true` | `false` |
| 索引 | `structural.enabled = true`，Atomic + Structural | `false`，Atomic |
| 目标 CE | `structural.ce_query_mode = "target_query"` | 保留配置；默认 Atomic Agent 走其原有目标路径 |
| 预算 | RRF 60，候选 100，CE 评分窗口 20，最终 10 块和 4096 正文 token | 原有配置继续生效 |

固定快照 `4d1dcc6a4601f5403d203578ae3ea6d4d1926620a7d8746d2e9f6374cd7c6afb`，Atomic 1,135 条、Structural 920 条。两套检索索引使用 BGE-M3 和原版 BM25，重排用 BGE-Reranker-v2-m3；冻结计划来自实测使用的 Ollama `qwen3:4b`。物理集合名、权重及 BM25 指纹见 [配置快照](../reproducibility/stage_10.json)。

冻结复算使用已有 Qdrant 集合与模型权重，按实际 Agent 策略 E 在首轮检索后停止。输出目录每次使用新路径。

```powershell
$py = 'G:/AI/envs/regulens/python.exe'
$out = 'evaluation/runs/stage10/recheck_frozen'
& $py -X utf8 scripts/evaluate_stage10.py --plans evaluation/runs/stage09/ab/plans.jsonl --model-replay evaluation/runs/stage10/ab/agent_model_replies.jsonl --output $out
Get-Content "$out/summary.json"
```

在线关闭 `REGULENS_EVIDENCE_RECOVERY` 可回到双语计划原路径，恢复 `REGULENS_TARGET_PLANNER=legacy` 和 `REGULENS_STRUCTURAL_ENABLED=false` 可回到日常默认组合。环境配置、索引验证命令和完整回滚示例见 [环境与使用](../setup_and_usage.md)。

## 验收记录

- **冻结复算通过。** A、B、C 各完成 26 条首轮轨迹。C 再次得到 Candidate FullRecall **26/26**、Reranker FullRecall **25/26**、Final FullRecall **22/26** 和 Final Chunk Recall **93.59%**。汇总的 SHA-256 相同，逐轨结果与选择反事实的解析记录相同。 [复算核对](../../evaluation/runs/stage11/verification/stage_10_replay.json) · [Stage 10 归档](../../evaluation/runs/stage10/ab/summary.json)
- **来源、服务和测试通过。** 英文 FORMEX 来源校验、默认 BM25 示例及两套现有 Qdrant 索引检查通过。84 项单元测试中 83 项通过，1 项因可选 Snowball 词干库缺失跳过。 [来源校验](../../evaluation/runs/stage11/verification/stage01_validation.log) · [Atomic 检查](../../evaluation/runs/stage11/verification/atomic_index.json) · [Structural 检查](../../evaluation/runs/stage11/verification/structural_index.json) · [测试日志](../../evaluation/runs/stage11/verification/tests.log)
- **历史材料保留。** 整理前后核对了原运行目录 171 个文件的路径、大小和修改时间。冻结输入、两套索引清单与 BM25 文件同时匹配 Stage 10 的 SHA-256。Stage 11 验证记录写入独立目录。 [验证快照](../reproducibility/stage_10.json)

- **导航检查通过。** 检查了 35 份 Markdown 中的 251 个本地相对链接，其中 7 个带页内锚点。确认复算与索引验证命令可执行。

## 已知限制

| 轨道 | 尚缺证据 | 首次丢失阶段 |
| --- | --- | --- |
| m05/en | Annex III(1) | 最终选择 |
| m05/zh | Annex III(1) | CE 前 20 |
| m06/en | Article 6(2) | 最终选择 |
| m06/zh | Article 6(2) | 最终选择 |

这四轨均已通过候选阶段。m05/en 相对 Stage 10 的实际 Legacy Agent 首轮仍退步。22/26 衡量冻结集的首轮检索及有限预算内的证据覆盖，完整 Agent 回答质量、法规结论和泛化表现仍需独立评估。 [逐证据诊断](../../evaluation/runs/stage10/ab/focus_diagnostics.jsonl)

## 下一阶段建议

项目展示可沿用本次冻结结果，配一个双语问题、对应英文原文和可点击定位的证据轨迹。后续开发优先完成独立标注签核与端到端人工复核，检验引用、证据充分性和拒答；是否调整默认开关留待验证完成后决定。
