> 历史记录。本文的德语、双语方案、测试结果及后续开发建议均属于当时的实现。当前范围以 README.md、AGENTS.md 和英文知识库报告为准。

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

Use the corrected `scripts/download_sources.py` included in `docs/stage_01_cellar_addendum.md` patch. It preserves ZIP and both XML members, validates language/version/date metadata, and creates SHA256 records.
