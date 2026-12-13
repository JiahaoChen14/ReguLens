# ReguLens 开发约定

## 当前评测约定

ReguLens 使用一套固定题集、Python 确定性指标和语义量表。每次评分只选一名评审者，默认由当前会话的 Codex 离线评分，仅在用户明确选择其他 LLM 时使用 regulens evaluate RUN --reviewer llm。Qwen3.5-9B 负责完整 Agent（Stage 10 C、策略 E，含内部核验）。禁止默认调用 4B、其他外部 Judge 或多模型复核。DeepSeek API 仅在用户明确要求接入后启用。

选择 Codex 时，逐题阅读 codex/tasks 中的原问、参考答案、法条、生成证据及轨迹，按任务量表写入 codex/reviews，给出具体理由，再执行 regulens replay RUN。选择其他 LLM 时使用独立的 llm/ 目录，回放加 --reviewer llm。缺评保持待评，禁止用历史分数填补。保留旧实验。

## 项目范围

ReguLens 的活动项目范围为 **English-only EU AI Act Legal Research Agent**。以 EUR-Lex 官方英文 Regulation (EU) 2024/1689 为唯一法规来源。支持中文和英文问题，默认用中文回答，并保留英文法律原文引用。

- 以 `02024R1689-20260727`（英文 `001.001`）为主语料。用 `32024R1689` 的 180 条英文 Recitals 作为独立补充资料。
- 从 `regulens.knowledge.db_path()` 或 `active_snapshot()` 解析 `data/processed/current.json` 指向的快照。批量操作固定解析后的路径。
- 德语解析、德英对齐、德语检索和混合语言检索属于历史实现。保留源文件、历史快照和数据库记录。遵循当前英文范围开发，暂不扩充 GDPR 或其他法规。
- 修改构建逻辑后，运行 `python scripts/build_knowledge.py` 生成并验证快照，若本机有 `tests/local/`，再运行 `python -m unittest discover -s tests/local -v`。保留源文及可追溯定位。对真实歧义或缺少外部目标的引用保留相应解析状态。
- [英文知识库](docs/guide.md#读取法规快照)说明当前数据契约与读取入口。运行、评审、日志及历史交接统一保存在本机 `experiments/`，不纳入版本控制。

评测统一遵循 [完整 Agent 评测](docs/evaluations/README.md)。Stage 10 C 为主评路径，保留已有实验的评分记录。候选数据不得直接作为正式 Gold，禁止用 Locked Test 调参或覆盖冻结输入。
