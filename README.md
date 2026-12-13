# ReguLens

ReguLens 是面向欧盟《人工智能法案》的法律研究 Agent。它在 EUR-Lex 官方英文语料上检索证据，支持中文和英文提问，以中文输出带英文原文引用的回答。条款位置、证据 ID 和引用片段可回查到固定知识快照。

Stage 10 在 13 道冻结多跳题的 26 条语言轨上，以双索引、双语目标规划和覆盖选择完成首轮检索评测。候选完整召回 **26/26**，重排前 20 **25/26**，最终前 10 **22/26**，最终 Chunk Recall **93.59%**。日常默认路径使用 Legacy Agent 和 Atomic Index。

## 交互菜单

按[本机运行说明](docs/evaluations/README.md)启动 Ollama 和 Qdrant，在 PowerShell 执行

```powershell
Set-Location 'G:\AI\ReguLens\ReguLens'
& 'G:\AI\envs\regulens\python.exe' -X utf8 -m evaluation.cli
```

菜单默认使用 Stage 10 C、策略 E、Qwen3.5-9B 和 BGE-M3 双索引。选择只在当前会话生效。

- 输入 `4`，再输入「《欧盟人工智能法案》第 1 条规定的立法目的是什么？」。查看回答、英文引文、状态和用量。问题、回答与完整轨迹以明文保存到 `evaluation/runs/custom/ask_*/`，不会加入题库。
- 输入 `3`，再输入 `a05`、`a05 a08` 或 `all`。仅接受 Dev，回车取消。查看 `evaluation/runs/dev_*/codex/python/summary.md`，后续按 Baseline 流程离线评分和回放。菜单不提供 Locked Test。
- 输入 `1` 查看 Ollama 报告支持文本生成的本地模型，按编号切换。其他模型的结构化输出能力需实测。输入 `2` 检查并选择检索配置。首次检查模型指纹和索引可能需要一些时间。输入 `0` 退出。

检索配置来自 `config/retrieval.toml` 和可选的 `config/profiles/*.toml`（同格式完整配置，沿用环境变量覆盖规则）。当前仅有 BGE-M3 配套索引。新增配置须使用现有编码器支持的模型，并提前为当前快照构建配套的原子和结构索引。菜单会校验两套 Dense 和 BM25 索引，校验失败时不会自动重建或回退。

## 完整 Agent Baseline

启动本机 Qdrant 和 Ollama 后，从仓库根运行下列命令。默认 Dev 34 题，使用 Qwen3.5-9B、Stage 10 C 和策略 E。命令完成后由当前会话中的 Codex 离线评分，Python 汇总。详见[运行、离线回放及题目清单](docs/evaluations/README.md)。

```powershell
& 'G:\AI\envs\regulens\python.exe' -X utf8 -m evaluation.baseline --split dev
```

## 文档

- [文档总入口](docs/README.md) · 项目介绍、架构、实验、运行与各阶段交接
- [环境与使用](docs/setup_and_usage.md) · 安装、索引验证、命令和回滚
- [Stage 10 冻结复算](docs/setup_and_usage.md#stage-10-replay) · 精确配置、索引与模型身份、冻结输入和运行命令
- [实验历程](docs/experiments.md) · Stage 01–10 的结论、比较口径与原始报告
- [Stage 11 收尾交接](docs/handoffs/stage_11.md) · 文档变更、验证结果与后续建议

> **Active** · 新评测遵循 [Evaluation Framework V2](docs/evaluations/README.md)。
