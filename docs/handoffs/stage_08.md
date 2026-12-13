# Stage 08 多跳检索交接

> **Historical** · 新评测遵循 [Evaluation Framework V2](../evaluations/README.md)。

双索引在 26 条冻结语言轨上将最终 FullRecall 从 **12/26 提升至 14/26**，共有 5 条恢复、3 条退步。配置保持 `structural.enabled = false`。恢复的是 m03/en、m11/zh、a11/zh 和 x76 英中两轨。m05/en、m13/zh、x74/en 在 CE 前 20 已经找齐，最终前 10 分别漏掉重排第 11、13、16 位的证据。

## 架构

```mermaid
flowchart TD
    F["冻结英文 FORMEX 与法律节点"] --> A["现有 Atomic Index"]
    F --> S["按法律单元派生结构块与原文坐标"]
    A --> S
    S --> SI["独立 Structural Index"]
    Q["原题 + 可用目标查询"] --> A
    Q --> SI
    A --> AR["原子 Dense + BM25 · 标准 RRF"]
    SI --> SR["结构 Dense + BM25 · 标准 RRF"]
    AR --> P["轮转、按原文和原子映射去重 · 最多 100"]
    SR --> P
    P --> C["BGE Cross-Encoder · 目标分别排序 / Global 回退"]
    C --> R["轮转交付 · 最多 10 块和 4096 正文 token"]
    R --> V["映射回原子 ID、逐字引文和法律坐标"]
```

- 两个索引共享 BGE-M3 查询向量。在各自的 Dense 与原版 BM25 结果上使用 RRF 60。每路取 100，按索引和查询轮转后给全池 CE 最多 100 个候选。可用的结构命中覆盖同源原子命中时，合用一个候选位置并携带原始通道排名。
- 结构索引由本项目的法律节点、原子证据和官方 FORMEX 生成。Stage 07 的 YiYang 输入和输出用于理解分块行为，生产实现由本项目数据契约独立实现。主正文使用 `02024R1689-20260727`，序言使用 `32024R1689`。
- 编号段、无编号条内子段、附件的顶层点和序言分别构建。长列表在已有原子法律边界切开，共用引导语在可容纳时随后的块中重复。768 模型 token 是可配置打包目标。超长单个原子单元保留完整正文，模型输入仍受各自的最大长度约束。
- 原文区间的单位是每个 FORMEX XML 的 `itertext()` Unicode 字符半开区间。块额外保留 XML locator、逐段区间和哈希。重复引导语通过多个精确区间表达，`source_start` 到 `source_end` 是外包区间。
- Agent 使用已有计划中的目标文本做 CE，不同目标间轮转。底层 API 缺少计划时使用原题中的显式目标，无法提取目标时用 Global CE。Agent 交付上限内先挑结构证据，再以这些结构块包含的原子正文创建引用选项，由现有验证器核对原子 ID、法律坐标和引文。

## 冻结 26 轨评测

基线复用 Stage 07 的 `reg_common_4096` 实测记录，采用每路 100、原题 CE、最终 10 块及 4096 正文 token。该记录的融合常数是 200，新链路采用生产 RRF 60。表中比较的是整条流水线。新链路通过生产 Retriever 入口执行一次 26 轨查询，测量时的双索引 I/O 顺序执行。当前实现并行执行同一查询的两套索引 I/O，通道及轮转顺序保持一致。评测仅把冻结原题交给检索入口，Gold 在评分时用于判断必要证据是否完整覆盖。

| 阶段 | FullRecall 基线 → 双索引 | Chunk Recall 基线 → 双索引 | MRR 基线 → 双索引 | nDCG 基线 → 双索引 |
| --- | --- | --- | --- | --- |
| Candidate@100 | 19/26 → 21/26 | 86.54% → 91.41% | 0.5111 → 0.5275 | 0.5084 → 0.3510 |
| Reranker@20 | 14/26 → 18/26 | 75.64% → 84.62% | 0.5383 → 0.5526 | 0.5223 → 0.3656 |
| Final@10 | 12/26 → 14/26 | 70.26% → 75.64% | 0.5383 → 0.5526 | 0.5047 → 0.3474 |

指标按轨平均，FullRecall 按完整轨计数。沿用 Stage 07 的 nDCG 规则时，结构和原子两种粒度增加了映射到必要证据的语料块，因而也改变理想排序的分母。运行时去重会减少实际列表中可获得相关性分数的块数。整轨覆盖的升降以 FullRecall 及下表核对。12 条未完整轨共缺 17 个必要证据到达事件，其中候选、重排和最终选择首次掉证据分别为 6、6、5 次。

每格为必要 Gold chunk 的命中数，左侧是基线，右侧是双索引。末列记录双索引中任一未交付证据首次缺失的阶段。

| 题号 | 语言 | Candidate | Reranker@20 | Final@10 | 首个失败阶段 |
| --- | --- | --- | --- | --- | --- |
| m01 | en | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 | 完整 |
| m01 | zh | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 | 完整 |
| m03 | en | 2/2 → 2/2 | 1/2 → 2/2 | 1/2 → 2/2 | 完整 |
| m03 | zh | 2/2 → 2/2 | 1/2 → 1/2 | 1/2 → 1/2 | Reranker Failure |
| m05 | en | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 1/2 | Final Selection Failure |
| m05 | zh | 2/2 → 2/2 | 2/2 → 2/2 | 1/2 → 1/2 | Final Selection Failure |
| m06 | en | 1/3 → 2/3 | 1/3 → 1/3 | 1/3 → 1/3 | Candidate Failure / Reranker Failure |
| m06 | zh | 2/3 → 3/3 | 1/3 → 2/3 | 1/3 → 1/3 | Reranker Failure / Final Selection Failure |
| m11 | en | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 | 完整 |
| m11 | zh | 2/2 → 2/2 | 1/2 → 2/2 | 1/2 → 2/2 | 完整 |
| m12 | en | 2/5 → 5/5 | 2/5 → 3/5 | 1/5 → 3/5 | Reranker Failure |
| m12 | zh | 3/5 → 3/5 | 3/5 → 2/5 | 2/5 → 2/5 | Candidate Failure / Reranker Failure |
| m13 | en | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 | 完整 |
| m13 | zh | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 1/2 | Final Selection Failure |
| a04 | en | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 | 完整 |
| a04 | zh | 1/2 → 1/2 | 1/2 → 1/2 | 1/2 → 1/2 | Candidate Failure |
| a11 | en | 1/2 → 1/2 | 1/2 → 1/2 | 1/2 → 1/2 | Candidate Failure |
| a11 | zh | 2/2 → 2/2 | 1/2 → 2/2 | 1/2 → 2/2 | 完整 |
| x71 | en | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 | 完整 |
| x71 | zh | 1/2 → 1/2 | 1/2 → 1/2 | 1/2 → 1/2 | Candidate Failure |
| x74 | en | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 1/2 | Final Selection Failure |
| x74 | zh | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 | 完整 |
| x76 | en | 2/2 → 2/2 | 2/2 → 2/2 | 1/2 → 2/2 | 完整 |
| x76 | zh | 2/2 → 2/2 | 1/2 → 2/2 | 1/2 → 2/2 | 完整 |
| x77 | en | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 | 完整 |
| x77 | zh | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 | 完整 |

### 重点案例

- **m12**。Article 5(1) 第一结构块把引导语和 (ba)、(bb) 保存在一起。英文候选覆盖 5/5，最终交付引导语、日期与罚款，共 3/5。(ba)、(bb) 的首次完整覆盖在 CE 第 22、36 名。中文候选缺少 (ba)、(bb)，引导语排 CE 第 31，最终保留日期及罚款，共 2/5。
- **x71**。英文双目标轮转把禁止条款从最终第 10 升到第 1，日期从第 2 到第 4，完整性 2/2。中文最终第 3 已交付禁止条款，日期对应的 Article 113 子段缺席于候选池，仍是 1/2。
- **m03**。两个必要段落在双语候选池都已命中。英文的算力与豁免目标把 Article 51(2) 和 Article 53(2) 交付到最终第 3 和第 2，恢复 2/2。中文走 Global 回退，Article 51(2) 在 CE 第 38，最终 1/2。
- **x76**。两轨候选池均完整。英文最后以第 2、4 位交付 Article 26(7) 和 Annex III(4)，中文以第 2、6 位交付。基线的附件在英文 CE 第 17，中文未进前 20。目标级 CE 和轮转下双轨最终恢复 2/2。

完整逐证据候选、Top-20、最终排名、全量 CE 排名及分目标排名见 [cases.jsonl](../../evaluation/runs/stage08/measured/cases.jsonl)。两索引 Dense、BM25、RRF 与目标 CE 的原始排名和分数见 [retrieval_traces.jsonl](../../evaluation/runs/stage08/measured/retrieval_traces.jsonl)。指标和版本见 [summary.json](../../evaluation/runs/stage08/measured/summary.json) 和 [manifest.json](../../evaluation/runs/stage08/measured/manifest.json)。

## 原子基线回归

核对原子 BM25 文件、原子 Dense manifest、1135 个已发布点及 reranker 权重指纹。使用历史原题和历史词法输入重跑 Dense、BM25、Hybrid、Hybrid + CE 每个完整序列，**104/104 匹配**。原 Stage 06 脚本依赖旧 checkout 的绝对路径，Stage 08 回归入口直接核对冻结排名和索引指纹。见 [atomic_regression.json](../../evaluation/runs/stage08/atomic-regression/atomic_regression.json)。

## 结构切块与原文映射验证

从固定快照构建并校验 **920** 个独立 Dense/BM25 结构块。**79 项自动测试全部通过**，覆盖法律边界、列表引导语、1135 个原子块到官方 XML 的逐段映射、去重、并行索引、预算和引用 ID 投影。并行实现通过 x76/zh 生产入口回归，候选顺序、通道与目标排序、最终选择和 token 数均与全量实测一致。见 [测试日志](../../evaluation/runs/stage08/tests.log) 和 [生产入口回归](../../evaluation/runs/stage08/measured/production_entry_check.json)。

首次运行的结构载荷中，序言字符偏移错误地按补充快照保留的文本累计。已改为按完整 FORMEX 字符流核对。发布后的 920 个 ID、正文、原子映射及向量与实测集合逐项相同，向量最大绝对差为 0。实测记录保留原样，已校正偏移以 [structural_coordinates.json](../../evaluation/runs/stage08/measured/structural_coordinates.json) 为准，验证结果见 [coordinate_verification.json](../../evaluation/runs/stage08/measured/coordinate_verification.json)。

## 构建与运行

从 ReguLens 仓库根目录执行。使用现有 Conda 环境、本地 BGE 权重及可用的 Qdrant。所有结构构建命令只发布到以 `_structural` 结尾的独立集合命名空间。

```powershell
$py = 'G:/AI/envs/regulens/python.exe'
& $py -X utf8 scripts/retrieval.py build --structural
& $py -X utf8 scripts/retrieval.py verify --structural

$env:REGULENS_STRUCTURAL_ENABLED = 'true'
& $py -X utf8 scripts/retrieval.py search 'What must a chatbot provider disclose, and what fine applies?' --top-k 10
Remove-Item Env:REGULENS_STRUCTURAL_ENABLED

& $py -X utf8 scripts/evaluate_stage08.py --verify-atomic --output evaluation/runs/stage08/recheck-atomic
& $py -X utf8 scripts/evaluate_stage08.py --output evaluation/runs/stage08/recheck
& $py -X utf8 -m unittest discover -s tests -v
```

通过 `structural.ce_query_mode = "global_query"` 可在功能开启时使用原题 CE。知识快照验证通过 `scripts/build_knowledge.py --output evaluation/runs/stage08/knowledge-verification` 发布到独立路径。

## 文件

| 类型 | 文件 |
| --- | --- |
| 新增生产代码 | `src/regulens/structural_chunks.py`、`src/regulens/dual_retrieval.py`、`src/regulens/retrieval_targets.py` |
| 修改生产代码 | `config/retrieval.toml`、`src/regulens/retrieval_config.py`、`src/regulens/retrieval.py`、`src/regulens/dense.py`、`src/regulens/rrf.py`、`src/regulens/agent_retrieval.py`、`src/regulens/agent.py` |
| 命令和测试 | 修改 `scripts/retrieval.py`，新增 `scripts/evaluate_stage08.py`、`tests/test_structural_retrieval.py` |
| 交付与运行产物 | `docs/handoffs/stage_08.md`、`evaluation/runs/stage08/`、`data/retrieval/regulens_eu_ai_act_structural/` 和独立 Qdrant 结构集合 |

## 下一阶段

优先修复**跨语言的目标查询质量**。使用问题内的事实和明确目标生成能独立检索的中英文查询，仍沿用同一预算及冻结评测，重点验证 m12 的禁止列表目标、x71 中文适用日期，以及 m03 中文算力阈值。
