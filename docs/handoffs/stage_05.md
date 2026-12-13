# ReguLens Stage 05 交接

> **Superseded** · 新评测遵循 [Evaluation Framework V2](../evaluations/README.md)。

Stage 05 在原有 Retriever 和 LangGraph 外增加独立的数据、指标、回放和导出层。法规来源是固定的 EUR-Lex 英文整合快照 `02024R1689-20260727`，Document Version 按快照字段记为 `001.001.0`。运行时校验数据文件 SHA-256、Stage 03.2 来源 SHA-256、活动知识快照及每项法条原文定位。原有历史文件及其计算口径在前后核对中一致。 [协议与标注规范](../evaluations/stage_05_protocol.md) · [真实联测及历史审计](../evaluations/stage_05_report.md)

## 数据交付

| 内容 | 位置和状态 |
| --- | --- |
| Agent Quality 数据 | 30 个题组，46 条问题。21 条开发，25 条锁定测试，30 条中文，16 条英文。全部待人审核验。 [JSONL](../../evaluation/datasets/agent_quality_v1.jsonl) |
| Schema | 问题、目标与依赖、证据组合、主张、官方定位、拒答理由及签核记录。 [JSON Schema](../../evaluation/datasets/agent_quality_v1.schema.json) · [运行时校验](../../evaluation/dataset.py) |
| 清单 | 冻结 Data SHA-256、版本及 Stage 03.2 输入。 [清单](../../evaluation/datasets/agent_quality_v1.manifest.json) |
| 历史基线 | Stage 03.2 和 Stage 04 Pilot/Holdout 只读保留。A–E 全量复跑完成 1,220 次，每策略 244 次。 [独立复跑文件](../../data/retrieval/stage_05_stage04_full.json) |

## Stage 06 调用

从项目根目录执行。使用既有 Python 3.11 环境，按 Stage 03 和 Stage 04 交接准备当前 Qdrant、模型和 Ollama 或 API 配置。 [Stage 03](stage_03.md) · [Stage 04](stage_04.md)

```powershell
$py = 'G:\AI\envs\regulens\python.exe'
$env:PYTHONPATH = 'src'
$env:PYTHONUTF8 = '1'
& $py -m evaluation.run --validate
& $py -m unittest discover -s tests -v

# 开发轨迹，原问题直接输入检索
& $py -m evaluation.run --capture-draft --stage retrieval --mode bm25 --output evaluation/runs/new_bm25

# 开发轨迹，原 Agent 生成路径和全模块观察
& $py -m evaluation.run --capture-draft --provider ollama --id s21-zh --output evaluation/runs/new_agent_trace

# Top-1 诊断，仅采集必要节点
& $py -m evaluation.run --capture-draft --provider ollama --config evaluation/diagnostic_top1.toml --stage planning --stage coverage --stage corrective --stage cross_reference --diagnostic corrective --output evaluation/runs/new_top1

# 固定种子 Stage 02 交叉引用探针
& $py -m evaluation.probe --seed 112799eb51fbf3855bd8e194b73c12f288f3967c429d8e6f07725396baec82ea --output evaluation/runs/new_cross.json
```

签核完成后，放出新的 JSONL 和同名 `.manifest.json`，记录版本并计算 `Get-FileHash -Algorithm SHA256`。下面的 `<…>` 是用户选定的文件或目录。正式评分拒绝 Draft，锁定测试不支持 Draft 采集。

```powershell
& $py -m evaluation.run --dataset '<已签核 JSONL>' --split dev --stage retrieval --mode hybrid_rerank --cutoffs 1,3,5,10 --output '<新目录>'
& $py -m evaluation.run --dataset '<已签核 JSONL>' --split test --provider ollama --stage all --output '<新目录>'
& $py -m evaluation.run --dataset '<已签核 JSONL>' --split dev --replay '<源运行 observations.json>' --reviews '<独立人工审核 JSON>' --output '<新目录>'
```

支持重复传 `--stage` 选择 `retrieval`、`planning`、`coverage`、`corrective`、`cross_reference`、`generation`、`citation`、`refusal`。无 `--stage` 默认全量。仅检索用 Stage 03 Retriever；仅含规划和证据类模块时 Agent 运行 retrieval-only。检索模式可选 `dense`、`bm25`、`hybrid`、`hybrid_rerank`。用 `--retrieval-config` 传 Stage 03 TOML，用 `--config` 的 `[agent]` 传 Stage 04 预算覆盖，用 `--strategy C|D|E` 选择工作流策略。用 `--id` 与 `--diagnostic` 选开发样本。全量 Stage 04 历史基线继续使用 `scripts/evaluate_stage04.py --provider ollama --sample full --output <新文件>`。

每次新运行自动导出 `observations.json`、`results.json`、`cases.csv`、`summary.md`、`bad_cases.json`、`manifest.json`、`review_schema.json`。观察文件逐题原子落盘，输出写入独立新目录。`observations.json` 的 `complete` 指采集完整，运行状态和各评测的可用样本见汇总。复制或归档输出目录即可导出。确定性指标、人工复核及 LLM Judge 分别使用独立指标名。运行文件记录配置、模型指纹、代码与 Prompt 哈希、依赖、调用次数、已报告 token、耗时。原始响应中可能含用户问题及模型内容；密钥不进入清单。

## Ragas Judge

安装在可共享既有 CUDA 依赖的隔离环境，保留 Stage 03、04 核心版本。只运行其他模块时沿用现有环境。早期的 0.4.3 安装在当前依赖环境中导入失败，固定到包含兼容修复的 0.4.4。 [可选依赖](../../requirements-stage05.txt) · [0.4.4 发布记录](https://github.com/vibrantlabsai/ragas/releases/tag/v0.4.4)

```powershell
& $py -m venv --system-site-packages .venv-stage05
$judgePy = '.\.venv-stage05\Scripts\python.exe'
& $judgePy -m pip install -r requirements-stage03.txt -r requirements-stage04.txt -r requirements-stage05.txt
$env:REGULENS_JUDGE_PROVIDER = '<ollama 或 openai_compatible>'
$env:REGULENS_JUDGE_BASE_URL = '<实现 OpenAI 兼容协议的 URL，通常以 /v1 结尾>'
$env:REGULENS_JUDGE_MODEL = '<独立 Judge 模型>'
$env:REGULENS_JUDGE_EMBEDDING_MODEL = '<同一 Judge 端点提供的嵌入模型>'
& $judgePy -m evaluation.run --dataset '<已签核 JSONL>' --split dev --replay '<Agent observations.json>' --stage generation --output '<新目录>'
```

兼容服务的密钥从 `REGULENS_JUDGE_API_KEY` 读入。输出预算由 `REGULENS_JUDGE_MAX_TOKENS` 控制，默认 4096。Ollama 默认请求 `reasoning_effort=none`，可通过 `REGULENS_JUDGE_REASONING_EFFORT` 配置，`auto` 时由端点使用其默认值。Judge 接收评分所需问题、回答、参考答案和上下文。同模型 ID 时清单标记 Self-evaluation，模型别名需在实验说明中补充。正式结果可加入同一轨迹的人工 Faithfulness 标签计算校准误差。 [Ollama 兼容接口](https://docs.ollama.com/api/openai-compatibility)

## 验收状态

| 状态 | 项目 |
| --- | --- |
| 测试通过 | Stage 01 文件与 CUDA 验证、Stage 03.2 `--prepare-only`、全部 65 项单元测试。新增测试覆盖版控门禁、跨段落命中区别、替代组、规划匹配、False Covered、拒答、引文、改写、真实引用边校验与 Judge 状态转换。 |
| 真实运行 | 5 条完整 Agent 开发轨迹、2 条 Top-1 开发诊断、21 条 BM25 开发检索、逐目标的查询扩展对照、以 Stage 02 真实边为基础的固定种子扩展探针。Ragas 四项通过非法律样本接口联测。 |
| 已实现、正式待运行 | 检索、语义规划、Query Expansion、Coverage、Corrective、Cross-reference、Ragas、答案与引文人工复核、拒答。正式运行依赖新的人工签核发行版，人工语义指标还要求独立轨迹审核。 |
| 尚未取得 | 40–50 条人工签核的正式 Golden release，独立二审裁定、正式 Judge 结果及人审校准、锁定测试分数，以及真实端到端纠错成功样本。 |
| 已知局限 | 单一模型验证与生成可能同源，语义裁定不能由现有 Agent 自证。引用定位正确和法规结论正确需要单独核验。没有独立人工核验的替代证据不会进入排名相关性标签。少量开发观察无法估计总体质量，历史曝光也限制了锁定集的独立性。 |

Stage 05 结果优先复核已记录的 `m11-en`、`u03-zh`、`x18-zh` 和 `s02-zh`。 [联测记录](../evaluations/stage_05_report.md)
