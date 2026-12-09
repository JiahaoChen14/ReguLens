# ReguLens Stage 01 — CELLAR Download Handoff Addendum

**Evidence date:** 2026-12-09  
**Status:** User-tested DE and EN CELLAR Formex ZIPs; both ZIP integrity checks and all XML parses passed.

## Actual download test results

Endpoint:
`https://publications.europa.eu/resource/celex/02024R1689-20260727`

Request headers:
- `Accept: application/zip;mtype=fmx4`
- `Accept-Language: deu` for German
- `Accept-Language: eng` for English

DE:
- HTTP 200
- Content-Type `application/zip;charset=UTF-8`
- 123,115 bytes
- SHA256 `3e7d21321a07183326a3c77365488f714c02f767eaaca9e775d8480515dee657`
- Final resource: `http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0003.01/zip`
- ZIP members:
  - `CL2024R1689DE0010020.0001.doc.xml`
  - `CL2024R1689DE0010020.0001.xml`
- Main XML root: `CONS.ACT`
- `INFO.CONSLEG`: `CONSLEG.REF=2024R1689`, `CONSLEG.DATE=20260929`, `DATE.LAST.MOD=20260929`, `PROD.SEQ=001.002.0`, `START.DATE=20260727`
- German language confirmed by `LG.DOC=DE`.

EN:
- HTTP 200
- Content-Type `application/zip;charset=UTF-8`
- 107,868 bytes
- SHA256 `655c4c6c957d1484426e1eb859a4fc65ad58978c1edd4d3a936fee87e4bf153b`
- Final resource: `http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip`
- ZIP members:
  - `CL2024R1689EN0010010.0001.doc.xml`
  - `CL2024R1689EN0010010.0001.xml`
- Main XML root: `CONS.ACT`
- `INFO.CONSLEG`: `CONSLEG.REF=2024R1689`, `CONSLEG.DATE=20260715`, `DATE.LAST.MOD=20260724`, `PROD.SEQ=001.001.0`, `START.DATE=20260727`
- English language confirmed by `LG.DOC=EN`.

## Interpretation

The common consolidated CELEX URI has `START.DATE=20260727`, but language-specific Formex production metadata differs. The `CONSLEG.DATE` is the production/consolidation metadata date, not the CELEX suffix date:
- DE Formex production sequence `001.002.0`, consolidation record date 2026-09-29.
- EN Formex production sequence `001.001.0`, consolidation record date 2026-07-15, last modified 2026-07-24.

The publication date of the original Official Journal act is 2024-07-12; the `DOC` member's `DATE ISO=20240613` records the act date (13 June 2024), not the OJ publication date.

Do not infer the language-specific production date from the CELEX suffix alone. Do not regex-count version strings across the whole XML: the English document contains references to other version labels. Read the attributes of the root `INFO.CONSLEG` element.

The downloaded `*.doc.xml` is a bibliographic/publication wrapper; the `CONS.ACT` XML is the consolidated legal act. Preserve both original members.

## Formal destination

```text
data/raw/
├── de/
│   ├── Regulation_EU_2024_1689_DE_02024R1689-20260727_001.002.fmx4.zip
│   └── formex/
│       ├── CL2024R1689DE0010020.0001.doc.xml
│       └── CL2024R1689DE0010020.0001.xml
├── en/
│   ├── Regulation_EU_2024_1689_EN_02024R1689-20260727_001.001.fmx4.zip
│   └── formex/
│       ├── CL2024R1689EN0010010.0001.doc.xml
│       └── CL2024R1689EN0010010.0001.xml
└── manifest.json
```

## Corrected downloader

Use `scripts/download_sources.py` from this addendum patch. It:
- negotiates Formex ZIP directly from CELLAR;
- checks final host, HTTP status, content type, ZIP integrity;
- parses XML and validates root, CELEX family, language, Formex version and dates;
- stores the original ZIP and extracted XML members;
- records SHA256 for ZIP and every extracted XML file;
- refuses to overwrite a differing file unless `--force` is explicit;
- records actual source and request URLs and download time in manifest.

Run:
```powershell
python scripts/download_sources.py
python -m unittest discover -s tests -v
```

Note: the corrected downloader's expected DE/EN metadata values are grounded in the user's actual ZIP inspection output. It should still be run locally to verify a fresh repeatable retrieval.
