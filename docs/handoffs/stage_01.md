# ReguLens — Stage 01 Handoff

**Evidence date:** 2026-12-09  
**Stage status:** Environment, official DE/EN source retrieval, extraction, and local integrity checks completed by user. Final regression tests and Git initialization remain to be confirmed after applying this patch.

## 1. Scope

ReguLens is a bilingual German/English EU AI Act research assistant with Chinese-language interaction. Stage 01 establishes the local environment and acquires official source documents. It does not implement chunking, retrieval, embeddings, reranking, or Agent orchestration.

## 2. Legal source identity

| Field | Value |
|---|---|
| Regulation | Regulation (EU) 2024/1689 |
| Original CELEX | `32024R1689` |
| Consolidated CELEX URI | `02024R1689-20260727` |
| Consolidation start date | 2026-07-27 |
| Original Official Journal publication date | 2024-07-12 |
| Source infrastructure | EUR-Lex / Publications Office CELLAR |
| Format | FMX4 ZIP containing Formex XML |

Language-specific metadata read from the root `INFO.CONSLEG` element of each `CONS.ACT` XML:

| Field | DE | EN |
|---|---|---|
| `LG.DOC` | `DE` | `EN` |
| `PROD.SEQ` | `001.002.0` | `001.001.0` |
| Language version | `001.002` | `001.001` |
| `CONSLEG.DATE` | `20260929` | `20260715` |
| `DATE.LAST.MOD` | `20260929` | `20260724` |
| `START.DATE` | `20260727` | `20260727` |

Do not assume the two languages have identical production metadata. Do not infer the version by counting version-like strings in the full XML; read `INFO.CONSLEG/@PROD.SEQ`.

## 3. User-tested official downloads

Request URL:
`https://publications.europa.eu/resource/celex/02024R1689-20260727`

Request headers:
- `Accept: application/zip;mtype=fmx4`
- `Accept-Language: deu` for DE
- `Accept-Language: eng` for EN

DE:
- HTTP 200; ZIP content type; 123,115 bytes.
- SHA256: `3e7d21321a07183326a3c77365488f714c02f767eaaca9e775d8480515dee657`
- Final URL: `http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0003.01/zip`
- Members: `CL2024R1689DE0010020.0001.doc.xml`, `CL2024R1689DE0010020.0001.xml`.
- Main legal XML root: `CONS.ACT`; ZIP integrity and both XML parses passed.

EN:
- HTTP 200; ZIP content type; 107,868 bytes.
- SHA256: `655c4c6c957d1484426e1eb859a4fc65ad58978c1edd4d3a936fee87e4bf153b`
- Final URL: `http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip`
- Members: `CL2024R1689EN0010010.0001.doc.xml`, `CL2024R1689EN0010010.0001.xml`.
- Main legal XML root: `CONS.ACT`; ZIP integrity and both XML parses passed.

The user subsequently ran the CELLAR downloader. Both archives and all four extracted XML files exist under `data/raw`; the manifest records their hashes, source URLs, dates, and language versions. The initial manifest incorrectly reports `validation.xml_file_count=0`; the patched downloader fixes this for future runs. The existing manifest should be regenerated only by a successful normal downloader run or carefully corrected after hash checks; do not delete source files.

## 4. Local environment — user-reported

| Component | Result |
|---|---|
| OS | Windows 11 Pro, build 26300 |
| Conda | 24.11.3 |
| Conda env | `G:\AI\envs\regulens` |
| Python | 3.11.18 |
| NVIDIA driver | 617.14 |
| GPU | NVIDIA GeForce RTX 4070, 12 GB |
| PyTorch | 2.11.0+cu128 |
| CUDA build | 12.8 |
| `torch.cuda.is_available()` | True |
| Total VRAM | 11.99 GiB |
| Free VRAM at test | 10.85 GiB |
| 1024x1024 CUDA matrix multiplication | PASS |
| `pip check` | No broken requirements found |
| NumPy | 2.4.6 |

No LLM weights were loaded. No LangGraph or vector index is required in Stage 01.

## 5. Known validation-script correction

The EUR-Lex web XML Notice endpoint returned HTTP 202 with an empty body in the user's environment. The validated CELLAR endpoint above is the supported retrieval route for this project. The local validator therefore checks the downloaded source URLs and files, manifest hashes, ZIP integrity, XML parsing, language, and Formex metadata; it does not re-request the broken XML Notice endpoint.

## 6. Apply and verify

Apply the accompanying Stage 01 fix patch, then run:

```powershell
conda activate G:\AI\envs\regulens
cd G:\AI\ReguLens\ReguLens_stage01_starter

python -m unittest discover -s tests -v
python scripts/validate_stage01.py
python -m pip check
```

The tests cover configuration loading, XML/HTML parsing, SHA256, payload classification, and DE/EN Formex metadata. The validator verifies local files and the existing manifest without redownloading or overwriting legal source data.

## 7. Expected data layout

```text
data/raw/
├── de/
│   ├── Regulation_EU_2024_1689_DE_..._001.002.fmx4.zip
│   └── formex/
│       ├── CL2024R1689DE0010020.0001.doc.xml
│       └── CL2024R1689DE0010020.0001.xml
├── en/
│   ├── Regulation_EU_2024_1689_EN_..._001.001.fmx4.zip
│   └── formex/
│       ├── CL2024R1689EN0010010.0001.doc.xml
│       └── CL2024R1689EN0010010.0001.xml
└── manifest.json
```

## 8. Stage 02 input contract

Stage 02 should:
- Read only the `CONS.ACT` main XML as the consolidated legal text; retain `DOC` metadata as provenance.
- Verify file hashes against `manifest.json` before parsing.
- Preserve legal hierarchy (Title, Chapter, Section, Article, paragraph, point, subpoint, Annex).
- Keep source language, CELEX, language version, Formex production sequence, and XML structural identifiers on every extracted unit.
- Avoid flattening the whole act into plain text before identifying structural boundaries.
- Treat DE and EN as separate official texts that may have language-specific metadata and editorial differences; do not assume one-to-one paragraph correspondence without alignment checks.
