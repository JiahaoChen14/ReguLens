# ReguLens

**English-only EU AI Act Legal Research Agent**

基于 EUR-Lex 官方英文《Regulation (EU) 2024/1689》开展法律检索与分析。用户可以用中文或英文提问，默认用中文回答，法律原文引用保留英文。

## 活动语料

- 主语料为 **2026-07-27 英文整合版**（CELEX `02024R1689-20260727`，英文版本 `001.001`）。整合版是文献参考工具，本身没有独立法律效力。
- 独立补充语料为 **2024-07-12 英文原始公布版**（CELEX `32024R1689`）的 180 条 Recitals。
- 德语解析、德英对齐、德语检索和混合语言检索已退出项目范围。保留已有原始文件、历史快照及数据库记录供追溯。当前不扩充 GDPR 或其他法规。

## 读取与验证

从项目根目录运行以下命令。本地验证使用 Python 3.11.18（`G:\AI\envs\regulens\python.exe`）。

```powershell
$env:PYTHONPATH = 'src'
python scripts/validate_stage01.py
python -m unittest discover -s tests -v
```

用 `regulens.knowledge.db_path()` 获取活动 SQLite 路径，用 `active_snapshot()` 获取包含 JSONL 的同一目录。需要重新生成活动知识库时运行 `python scripts/build_knowledge.py`。源文件已在本地，构建会校验 manifest 中的英文文件 SHA-256。需要重新获取整合版时，`python scripts/download_sources.py` 从官方 CELLAR 获取英文 FMX4。

[英文知识库报告及 Stage 03 读取示例](docs/handoffs/stage_02_english_only.md)
