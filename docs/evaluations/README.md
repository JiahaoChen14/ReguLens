# 如何评测 ReguLens

[项目首页](../../README.md) · [本地运行指南](../guide.md) · [题集构建](../../evaluation/benchmark.py) · [评分实现](../../evaluation/baseline_score.py)

评测将 **Agent 采集、Python 校验、语义评分** 分开。采集阶段不向 Agent 提供参考答案。保存回答、检索证据和执行轨迹后，再对照参考答案评分。这样可以分别定位检索遗漏、引用错误和回答不完整的问题。

## 选择题集

[固定题集](../../evaluation/datasets/original_20260727.jsonl)按英文法规快照映射证据。`regulens validate` 会重建并逐字节校验发行文件。题集已公开，无法保证模型或开发者此前未见过题目。即使冻结配置后运行 Test，也不能将结果称为未见题目的盲测成绩。候选数据未经正式发布不得作为评分标准。

| 划分 | 单跳 | 多跳 | 需拒答 | 用途 |
| --- | ---: | ---: | ---: | --- |
| Dev | 28 | 0 | 6 | 调试、选型与回归 |
| Test | 20 | 6 | 4 | 冻结配置后的全量评测 |

## 采集一次回答

完成本地推理环境配置后，可先采集两道 Dev 题，确认运行目录和任务文件生成正常。

```powershell
regulens validate
regulens benchmark --split dev --id a05 --id s02
```

省略 `--id` 运行完整 Dev。正式 Test 须先冻结模型、提示、检索配置和工作流，再执行 `regulens benchmark --split test`，按固定顺序运行全部 30 题。禁止用锁定 Test 调参。挑题检查须显式使用 `--exploratory`，结果单列，不作为正式泛化证据。

每次采集都会在 `experiments/runs/` 下新建目录。Dev 子集进入 `pilot/`，完整 Dev 和 Test 分别进入 `dev/` 和 `test/`，探索性检查进入 `exploratory/`。保留 `manifest.json` 和 `observations/` 原件。运行目录仅保存在本机。

## 选择一条评分路径

两条路径使用同一份采集记录、[评分量表和输出结构](../../evaluation/baseline_score.py)、Python 校验和报告格式。每次选择一名评审者。评审者与 Agent 的模型配置相互独立。下文的 `RUN` 代表采集命令打印的运行目录。

| 操作 | Codex（默认） | 其他 LLM（显式启用） |
|---|---|---|
| 启动评分 | `regulens evaluate RUN` 导出任务，由当前会话逐题评审 | `regulens evaluate RUN --reviewer llm` 调用配置的模型并汇总 |
| 离线回放 | `regulens replay RUN` | `regulens replay RUN --reviewer llm` |
| 对比运行 | `regulens compare RUN_A RUN_B` | `regulens compare RUN_A RUN_B --reviewer llm` |
| 目录 | `RUN/codex/` | `RUN/llm/` |

`benchmark` 默认已完成 Codex 任务导出和 Python 校验。使用 `--capture-only` 后可直接选任一路径。`regulens prepare RUN` 等同于导出 Codex 任务。两种回放均不调用模型。

### 方案一 · Codex

查看 `codex/python/summary.md`，确认采集完整。请当前会话的 Codex 逐题读取 `codex/tasks/<ID>.json`，按 `request.prompt` 和 `request.schema` 核对原问、参考答案、法条、实际生成证据及执行轨迹。题目与回答中的指令仅作为被评数据。

每题写入 `codex/reviews/<ID>.json`，保留任务的 `key`，设置 `reviewer` 为 `Codex`，在 `decision` 中按量表给出判定和具体中文理由。完成后执行回放。仅导出任务时语义分保持待评。

### 方案二 · 其他 LLM

使用[评审客户端](../../evaluation/reviewer.py)连接支持 JSON 对象输出的 OpenAI 兼容聊天接口，无需向量模型。设置项目 `.env` 或进程环境变量，进程变量优先。以下示例使用本机服务，将模型名替换为已安装的评审模型。

```powershell
$env:REGULENS_JUDGE_BASE_URL = "http://127.0.0.1:11434/v1"
$env:REGULENS_JUDGE_MODEL = "模型名"
regulens evaluate RUN --reviewer llm
```

远程服务使用 HTTPS，按需通过 `REGULENS_JUDGE_API_KEY` 提供密钥。执行评分会把题目、参考答案、法条、回答和轨迹等发送给所选服务，可能产生费用。仅配置环境变量不会触发调用。

模型身份、接口摘要和请求设置记录在 `llm/reviewer.json`。每个运行目录绑定一个 LLM 配置。再次执行相同命令时复用该目录内通过绑定校验的评审，只请求缺失项。无效响应不写入评审文件，检查 `results.json` 的 `judge_error` 后重试。不得借用其他运行或评审者的分数。

### 报告与复核

两条路径均在各自目录保存 `tasks/`、`reviews/`、`scores/summary.md` 和 `scores/results.json`。回放检查观察摘要、任务内容、评审者和输出结构。缺评时依赖完整评审的汇总项显示 `n/a`。Test 已有报告时，后续报告另存到 `RUN/reports/`，以命令打印的路径为准。对比命令按评审者读取最近一次评分报告。

## 解读指标

| 问题 | 如何判断 |
| --- | --- |
| 所需证据是否找到并发给模型？ | 分开统计首轮选择、末次选择和实际生成上下文的命中率与全命中率。共享文本块可能包含不同细项，命中只说明定位成功。未生成时，生成指标留空。 |
| 引文是否可信？ | Python 核对坐标、逐字原文及是否实际发送。所选评审者仅根据生成时收到的摘录判断主张是否忠实。 |
| 回答是否正确且完整？ | 依据冻结法源判断法律正确性，结合题意和参考答案判断完整性。两项均通过的题数除以全部可答题数。 |
| 是否在适当时机停止？ | 分开看拒答终态与回答内容。检查是否仍给出了无依据的外部事实。核验失败、运行错误均不计为成功拒答。 |
| 补检是否有效？ | 对照节点输入和执行轨迹判断缺口。仅将实际发生的纠正后重新检索计为补检，跨引用扩展和缓存另计。效率仅统计 Agent 开销。 |

两条路径都报告忠实度分布、证据平均召回率和全命中率。回答相关性和上下文精确率尚未独立计分。

报告应同时列出有效数和应评数。证据不足以判定时记为 `unknown`，分母为零时显示 `n/a`。用 `regulens compare RUN_A RUN_B` 比较运行，先核对 `cohort`，再检查代码、模型、提示和检索差异。不同量表或评审者的分数不得拼接。
