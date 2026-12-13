# ReguLens Stage 04 交接

Stage 04 将现有英文 EU AI Act 快照和 Stage 03 的 `Retriever.retrieve()` 接入 LangGraph。答案默认使用中文并附英文原文。知识库入口、检索模式、模型配置和 Stage 03.2 Gold 文件沿用本地既有版本。 [英文知识库](stage_02_english_only.md) · [Stage 03](stage_03.md) · [Stage 03.2](stage_03_2.md)

## Windows / Python 3.11

在项目根目录执行。首次使用保留 Stage 03 的 CUDA PyTorch，按其交接启动本机 Qdrant、打开已有 Collection，并准备同一套 BGE 模型。Ollama 另行启动，模型名称与服务端已安装的标签一致。

```powershell
$py = 'G:\AI\envs\regulens\python.exe'
& $py -m pip install -r requirements-stage04.txt
$env:PYTHONUTF8 = '1'
$env:REGULENS_LLM_PROVIDER = 'ollama'
$env:OLLAMA_BASE_URL = 'http://127.0.0.1:11434'
$env:OLLAMA_MODEL = 'qwen3:4b'
& $py scripts/run_agent.py '欧盟人工智能法案第 4 条要求什么？' --trace data/retrieval/my_stage04_trace.json
& $py -m unittest discover -s tests -v
& $py scripts/evaluate_stage04.py --provider ollama --sample holdout --output data/retrieval/my_stage04_holdout.json
```

`--sample full` 运行全部 110 道已映射题和 12 道无答案诊断题的中英文轨。每组对应 244 次工作流调用。脚本拒绝覆盖已有实验文件，每次工作流结束即原子更新报告，`complete` 为 `true` 才表示该次完整样本跑完。连接本机服务的 Codex 沙箱进程需要 localhost 执行权限。PowerShell 7 读取轨迹可用 `ConvertFrom-Json -AsHashtable` 保留 `celex` 和 `CELEX` 两个字段。 [Stage 03 环境配置](stage_03.md)

API 模型配置使用 `REGULENS_LLM_PROVIDER=openai_compatible` 和现有 `OPENAI_BASE_URL`、`OPENAI_MODEL`、`OPENAI_API_KEY`。兼容端点的 Base URL 应含其版本路径，例如以 `/v1` 结尾。Ollama 使用服务端 JSON Schema，兼容端点使用 JSON 模式，两者都在本地通过 Pydantic 校验。 [Ollama 结构化输出](https://docs.ollama.com/capabilities/structured-outputs)

## Stage 05 稳定调用接口

从服务启动时打开一次 Agent。请求结束仅释放该请求的状态，服务退出时关闭模型连接与 Retriever。项目目前通过 `PYTHONPATH=src` 暴露包。

```python
from regulens.agent import AgentConfig, open_agent

with open_agent(provider="ollama", config=AgentConfig()) as agent:
    result = agent.invoke("第 6 条第 2 款和附件 III 如何衔接？")
    print(result["status"], result["answer"])
    # 服务可直接将 result 序列化为 JSON。
```

| 字段 | 展示含义 |
| --- | --- |
| `status`、`answer` | 最终状态与中文 Markdown。状态包含 `answered`、`insufficient_evidence`、`verification_failed`、`unclear`、`out_of_scope`、`error` 和评估用 `retrieval_complete`。 |
| `claims` | 已输出主张及其类别、章节、研究目标 ID、`evidence_chunk_ids` 和原文引文。 |
| `citations` | 已输出引文、Article / Paragraph / Annex / Recital、CELEX、版本、URL 与确定性检查结果。 |
| `merged_chunks` | 当前候选上下文、英文原文、Stage 02 定位元数据、合并排名和全部来源目标。 |
| `retrieved_chunks` | 按轮次和目标保存原始结果，包括三路查询、Stage 03 原始分数、排名和耗时。 |
| `graded_chunks`、`sub_queries`、`coverage_assessments` | 逐目标 Chunk 相关性、研究计划及依赖、覆盖状态、支持证据和缺项。 |
| `cross_reference_chunks` | 来源 Chunk、Stage 02 引用 ID、来源与目标节点、深度和目标 Chunk。 |
| `execution_trace` | 节点顺序、耗时、查询、分类、覆盖、模型调用和 token 用量。含历史草稿及核验失败记录，仅在调试界面按状态展示。 |
| `verification_result` | 本轮每项引文的存在性、成员资格、坐标匹配、原文匹配、逐主张语义核验及未被支持的目标。 |

面向用户的答案只取 `answer`，已核验结论与引用只取顶层 `claims` 和 `citations`。拒答时会清空这两组字段，逐次尝试仍可在 trace 查看。每次调用状态独立，可将同步 `invoke()` 放入服务工作线程。现有 Stage 03 Retriever 内部串行保护 CUDA 模型独占，Agent 会并发提交互不依赖的目标，并保持计划顺序归并结果。构造阶段和 Retriever 基础设施故障会抛异常，由 Web 服务统一处理。

## 条件路由

```mermaid
flowchart TD
    U[问题理解] --> P[研究计划]
    U -->|范围外| F[结束]
    P -->|目标不清楚| F
    P --> X[查询扩展]
    X --> R[Stage 03 多查询检索与合并]
    R --> G[Chunk 相关性]
    R -->|A 或 B| F
    G --> C[逐目标证据覆盖]
    C -->|依赖已满足且仍有目标| X
    C -->|交叉引用或证据缺项| L[解析已存在的引用边]
    L -->|新增候选| G
    C -->|证据缺项且预算允许| W[改写缺项查询]
    L -->|没有新增候选且仍可纠错| W
    W -->|有新查询| R
    C -->|所有目标均充分| A[生成中文主张]
    L -->|扩展完成且全部充分| A
    W -->|预算耗尽或无充分证据| F
    C -->|无法作答或预算耗尽| F
    A --> V[确定性引文校验与独立语义核验]
    V -->|通过或用尽重试| F
    V -->|仍可重试| A
```

`AgentState` 是 TypedDict，模型输出用 Pydantic 约束。研究计划要求依赖先于下游目标，Single-hop 固定为一个目标并保留原句。独立目标同波提交。依赖目标的扩展 Prompt 会接收前置目标支持原文。没有充分证据的前置目标会阻止下游检索和完整答案生成。默认不需要持久化 checkpointer。 [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)

中文首轮 Dense 保留中文问题，依赖型搜索会补充根据前置证据生成的英语线索。BM25 用扩展节点提供的英文术语，Reranker 保留原问题，拆分后附目标上下文。合并按目标轮转，优先交错新批次、交叉引用与既有批次。Article Cap 默认 3，允许同一条中多个段落，保留每个目标和轮次的召回来源。重复三路查询复用已发出的结果。交叉引用仅从 Stage 02 已解析的内部边进入同文档目标，来源按原文段落关联，并受边和深度预算控制。

| 默认预算 | 数值 |
| --- | ---: |
| 每次检索与合并候选上限 | 10 |
| 每 Article 合并上限 | 3 |
| Query Rewrite 轮次 | 2 |
| 检索轮数 | 6 |
| 每轮查询数 | 4 |
| 总 Retriever 调用 | 10 |
| 交叉引用深度 / 结果 / 每条边目标 | 2 / 6 / 2 |
| 首次生成及重试合计 | 2 |
| 检索阶段每次结构化输出校验的额外尝试 | 1 |

相关性分为 Relevant、Partially Relevant、Irrelevant、Insufficient Evidence。覆盖另判 Covered、Partially Covered、Missing、Conflicting、Unanswerable。如果模型判为 Unanswerable，且快照中存在问题明确指定、候选尚未召回的条款，工作流改判为 Missing 并允许纠错。Covered 需要可用 Chunk ID，所有目标 Covered 才生成。模型选择候选的 Chunk 和片段 ID，代码填入英文原文和条款坐标。验证器从同快照 SQLite 逐条读取真值，检查 Chunk 存在性、证据集合资格、坐标和逐字引文，再用独立 LLM 调用核验每条主张及其目标。检索文本在模型请求中始终作为不可信数据。 [Ollama Chat API](https://docs.ollama.com/api/chat)

## 文件清单

- 实现与 schema。 [agent.py](../../src/regulens/agent.py) · [agent_schema.py](../../src/regulens/agent_schema.py) · [agent_retrieval.py](../../src/regulens/agent_retrieval.py) · [agent_verifier.py](../../src/regulens/agent_verifier.py) · [agent_model.py](../../src/regulens/agent_model.py)
- 九份独立 Prompt 和依赖清单。 [agent_prompts](../../src/regulens/agent_prompts/) · [requirements-stage04.txt](../../requirements-stage04.txt)
- CLI、评估及测试。 [run_agent.py](../../scripts/run_agent.py) · [evaluate_stage04.py](../../scripts/evaluate_stage04.py) · [test_agent.py](../../tests/test_agent.py)
- 实验、逐题数据和实测执行轨迹见 Stage 04 评估报告。 [评估报告](../evaluations/stage_04_report.md)

## 当前限制

- Stage 02 未解析、歧义和外部引用无法扩展。扩展上限控制候选规模，深度限制可能遗漏后续条款。
- Article Cap 与固定候选上限可能挤出 Gold 段落。后续应在与测试集隔离的开发样本上调整合并策略，并报告每条引文的覆盖变化。
- 覆盖评估和引文语义支持仍由模型判断。后续可加入人工双标，量化充分性误判与验证漏检，并比较开放式问题和精确条款问题。
- 兼容 API 路径需要用目标 Provider 运行真实集成。当前本机模型路径和批量推理延迟见实验记录。

> **Historical** · 新评测遵循 [Evaluation Framework V2](../evaluations/README.md)。
