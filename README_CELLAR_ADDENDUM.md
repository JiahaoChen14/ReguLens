> 历史记录。本文的德语、双语方案、测试结果及后续开发建议均属于当时的实现。当前范围和入口见 [项目总览](docs/project_overview.md) 与 [英文知识库报告](docs/handoffs/stage_02_english_only.md)。

> **Historical** · 新评测遵循 [Evaluation Framework V2](docs/evaluations/README.md)。

## Official CELLAR Formex retrieval (verified locally)

The EUR-Lex XML Notice web endpoint returned HTTP 202 with an empty body for both languages in the user's environment. The official Publications Office CELLAR content-negotiation endpoint worked.

```powershell
curl.exe -L -H "Accept:application/zip;mtype=fmx4" -H "Accept-Language:deu" "https://publications.europa.eu/resource/celex/02024R1689-20260727" -o de.zip
curl.exe -L -H "Accept:application/zip;mtype=fmx4" -H "Accept-Language:eng" "https://publications.europa.eu/resource/celex/02024R1689-20260727" -o en.zip
```

Actual Formex metadata from the user's ZIP inspection:
- DE: `PROD.SEQ=001.002.0`, `CONSLEG.DATE=20260929`, `DATE.LAST.MOD=20260929`, `START.DATE=20260727`.
- EN: `PROD.SEQ=001.001.0`, `CONSLEG.DATE=20260715`, `DATE.LAST.MOD=20260724`, `START.DATE=20260727`.

These values are read from the root `INFO.CONSLEG` element of the `CONS.ACT` member, not by regex-counting strings in the full XML.

The current English download entry is [scripts/download_sources.py](scripts/download_sources.py). The script preserves the official source artifacts and their checksums. See [environment and usage](docs/setup_and_usage.md) for current commands.
