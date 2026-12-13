# 环境与使用

命令在包含 `README.md`、`src/` 和 `scripts/` 的仓库根目录执行。本机实际 checkout 为 `G:\AI\ReguLens\ReguLens`。PowerShell 示例中的解释器按本机环境设置。

## 环境和服务

- Python 3.11 与 CUDA 版 PyTorch。本机验证用 Python 3.11.18、PyTorch 2.11.0+cu128、CUDA 12.8。
- Qdrant 需打开已有集合。本机服务为 `http://127.0.0.1:6333`，验证版本为 1.20.3。服务停机时，在独立终端以现有数据目录启动，例如在 `G:\AI\Qdrant` 执行 `.\qdrant.exe`。
- BGE-M3 和 BGE-Reranker-v2-m3 从本机目录离线加载。可用 `REGULENS_EMBEDDING_PATH`、`REGULENS_RERANKER_PATH` 改变路径，冻结复算需要相同权重。 [检索配置](../config/retrieval.toml)
- 在线 Agent 可使用本机 Ollama，或配置兼容接口的 `OPENAI_BASE_URL`、`OPENAI_MODEL`、`OPENAI_API_KEY`。兼容端点应包含所需版本路径。 [环境变量模板](../.env.example)

```powershell
$py = 'G:/AI/envs/regulens/python.exe'
& $py -m pip install -r requirements-stage03.txt -r requirements-stage04.txt
```

Stage 05 的可选 Judge 依赖见 [Stage 05 交接](handoffs/stage_05.md)。依赖已安装时可以直接执行下面的验证。

## 日常运行

新评测使用[完整 Agent Baseline](evaluations/README.md)。当前知识库为 `34dbf33dcef8…`，两套索引分别有 1,125 和 916 条。下方 Stage 10 冻结复算使用历史快照。

```powershell
$py = 'G:/AI/envs/regulens/python.exe'
& $py -X utf8 scripts/validate_stage01.py
& $py -X utf8 scripts/retrieval.py verify
& $py -X utf8 scripts/retrieval.py search 'Article 6(2)' --mode bm25 --article 6
& $py -X utf8 -m unittest discover -s tests -v

$env:OLLAMA_MODEL = 'qwen3.5:9b-q4_K_M'
& $py -X utf8 scripts/run_agent.py --provider ollama '欧盟人工智能法案第 4 条要求什么？'
```

`retrieval.py search` 是直接检索诊断入口。需要 Agent 规划、覆盖审核或回答时使用 `run_agent.py`，可用 `--trace <输出路径>` 保存完整轨迹。

`regulens.knowledge.active_snapshot()` 返回活动知识快照目录，`db_path()` 返回相应 SQLite 路径。需要构建新快照时，`scripts/build_knowledge.py --output <独立目录>` 由已校验来源生成独立快照。省略 `--output` 会发布到默认活动目录。`scripts/download_sources.py` 可从 CELLAR 获取官方英文 FORMEX。索引重新发布使用 `scripts/retrieval.py build` 或 `build --structural`。冻结复算需要已发布集合的身份和原始文件，重建产物可能有不同的集合版本。 [英文知识库与读取约定](handoffs/stage_02_english_only.md)

## 配置和回滚

| 功能 | 配置字段 | 环境变量 | 日常默认 | Stage 10 恢复臂 |
| --- | --- | --- | --- | --- |
| Structural Index | `structural.enabled` | `REGULENS_STRUCTURAL_ENABLED` | `false` | `true` |
| Bilingual Target Planner | `target_planner.mode` | `REGULENS_TARGET_PLANNER` | `legacy` | `bilingual` |
| Evidence Recovery | `evidence.recovery` | `REGULENS_EVIDENCE_RECOVERY` | `false` | `true` |
| 目标 CE | `structural.ce_query_mode` | 使用 TOML | `target_query` | `target_query` |

下面的开关适用于在线 Agent 演示。冻结评测脚本会自行给三个臂设置相应开关。

```powershell
$env:REGULENS_STRUCTURAL_ENABLED = 'true'
$env:REGULENS_TARGET_PLANNER = 'bilingual'
$env:REGULENS_EVIDENCE_RECOVERY = 'true'
$env:OLLAMA_MODEL = 'qwen3.5:9b-q4_K_M'
& $py -X utf8 scripts/run_agent.py --provider ollama '通用人工智能模型在什么情况下被推定具有系统性风险？'

# 单独回退恢复算法，继续使用双语规划和双索引
$env:REGULENS_EVIDENCE_RECOVERY = 'false'

# 回到日常 Legacy + Atomic
$env:REGULENS_TARGET_PLANNER = 'legacy'
$env:REGULENS_STRUCTURAL_ENABLED = 'false'
```

<a id="stage-10-replay"></a>

## Stage 10 冻结复算

**使用已有数据和索引。** Stage 10 历史快照 ID 为 `4d1dcc6a4601f5403d203578ae3ea6d4d1926620a7d8746d2e9f6374cd7c6afb`。复算入口读取历史 BM25 和 `manifest-<快照ID>.json`，无需切换活动知识库。下方的 verify 检查活动索引，复算入口另行核对历史索引。精确版本、冻结输入 SHA-256 和测试记录见 [配置与版本快照](reproducibility/stage_10.json)。

| 组件 | 固定身份 |
| --- | --- |
| Atomic · 1,135 条 | `regulens_eu_ai_act__4d1dcc6a4601_b9a84d73c66c` |
| Structural · 920 条 | `regulens_eu_ai_act_structural__4d1dcc6a4601_6373598b5f5e`，chunker v1，结构打包目标 768 token |
| 检索与重排模型 | `BAAI/bge-m3` · FP16、batch 8；`BAAI/bge-reranker-v2-m3` · FP16、batch 4。输入上限均为 1024 token |
| 规划 | 实测使用 Ollama `qwen3:4b`。复算使用 Stage 09 双语回复和 Stage 10 Legacy/理解/扩写的冻结回复，运行时没有 Ollama 请求 |
| 预算 | 原版 BM25、标准 RRF 60、共享候选 100、CE 前 20 评分窗口、最终最多 10 块及 4096 BGE tokenizer 正文 token |

```powershell
$py = 'G:/AI/envs/regulens/python.exe'
& $py -X utf8 scripts/retrieval.py verify
& $py -X utf8 scripts/retrieval.py verify --structural

# 每次选择一个新的输出目录
$out = 'evaluation/runs/stage10/recheck_frozen'
& $py -X utf8 scripts/evaluate_stage10.py --plans evaluation/runs/stage09/ab/plans.jsonl --model-replay evaluation/runs/stage10/ab/agent_model_replies.jsonl --output $out
Get-Content "$out/summary.json"
```

此入口使用真实 `ReguLensAgent.invoke`，采用策略 `E`，在首次检索及证据合并后停止。A 为 Legacy，B 为 Bilingual，C 为 Bilingual + Evidence Recovery。三臂均启用 Structural Index 和目标 CE。查看 `summary.json` 的 `recovery_agent`，三个阶段的 `full_tracks` 应为 **26、25、22**，`final.chunk_recall` 应为约 **0.9359**。TOML 的 `ranking.top_k = 5` 是日常直接 Retriever 的默认返回值。本次 Agent 使用自己的 Top-10。

在线重新生成 Legacy 计划时，去掉 `--model-replay`，指定 `--provider ollama` 并设 `OLLAMA_MODEL=qwen3:4b`。核对归档指标时使用上述冻结命令。 [Stage 10 交接](handoffs/stage_10.md) · [归档指标](../evaluation/runs/stage10/ab/summary.json)

> **Active** · 新评测遵循 [Evaluation Framework V2](evaluations/README.md)。
