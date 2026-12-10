# ReguLens 开发约定

ReguLens 的活动项目范围为 **English-only EU AI Act Legal Research Agent**。以 EUR-Lex 官方英文 Regulation (EU) 2024/1689 为唯一法规来源。支持中文和英文问题，默认用中文回答，并保留英文法律原文引用。

- 以 `02024R1689-20260727`（英文 `001.001`）为主语料。用 `32024R1689` 的 180 条英文 Recitals 作为独立补充资料。
- 从 `regulens.knowledge.db_path()` 或 `active_snapshot()` 解析 `data/processed/current.json` 指向的快照。批量操作固定解析后的路径。
- 德语解析、德英对齐、德语检索和混合语言检索属于历史实现。保留源文件、历史快照和数据库记录。遵循当前英文范围开发，暂不扩充 GDPR 或其他法规。
- 修改构建逻辑后，运行 `python scripts/build_knowledge.py` 生成并验证快照，再运行 `python -m unittest discover -s tests -v`。保留源文及可追溯定位。对真实歧义或缺少外部目标的引用保留相应解析状态。
- [英文知识库交接](docs/handoffs/stage_02_english_only.md)记录当前数据契约与读取入口。早期交接用于追溯。
