# ReguLens

A bilingual German/English EU AI Act research assistant with Chinese-language interaction.

## Stage 01 scope

- Regulation (EU) 2024/1689 only.
- Consolidated CELEX: `02024R1689-20260727`.
- German version label: `001.002`.
- English version label: `001.001`.
- Languages: German (`DE` / `DEU`) and English (`EN` / `ENG`).
- Source: EUR-Lex and official Publications Office resources linked from EUR-Lex.
- Preferred format: official FMX4/Formex XML; fallback: EUR-Lex HTML.

Version labels are language-specific. The German consolidated text includes the German-only corrigendum published 2026-09-29 (C2), while the English text remains `001.001`.

The consolidated text is a documentation tool and has no independent legal effect.

## Environment

The user's verified local setup:
- Windows 11 Pro, build 26300
- Conda 24.11.3
- Python 3.11.18 at `G:\AI\envs\regulens`
- NVIDIA driver 617.14
- RTX 4070 12 GB
- PyTorch 2.11.0+cu128; CUDA available; GPU matrix test passed

Install NumPy if not yet installed:

```powershell
python -m pip install numpy
```

Stage 01 uses Python standard library for HTTP, XML, HTML, hashing, ZIP handling, and TOML configuration. PyTorch is installed separately using the CUDA 12.8 wheel selected for the local driver. No LLM weights are loaded.

## Download official law files

```powershell
python scripts/download_sources.py
```

The script requests the EUR-Lex XML notice, follows language-specific FMX4/Formex links, and falls back to EUR-Lex HTML if Formex cannot be retrieved. It records per-language version labels, source/notice/manifestation URLs, UTC download time, size, and SHA256 in `data/raw/manifest.json`.

Actual extensions depend on the format EUR-Lex provides. HTML fallback files stay `.html`; they are never renamed `.xml`.

The script refuses to replace different existing files unless `--force` is supplied.

Manual fallback:
- DE: https://eur-lex.europa.eu/legal-content/DE/TXT/HTML/?uri=CELEX%3A02024R1689-20260727
- EN: https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX%3A02024R1689-20260727

## Validate

```powershell
python scripts/check_environment.py
python scripts/validate_stage01.py
python -m unittest discover -s tests -v
```
