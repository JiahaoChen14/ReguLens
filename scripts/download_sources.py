from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
STAGING = ROOT / "data" / "staging"

CELEX = "02024R1689-20260727"
ORIGINAL_CELEX = "32024R1689"
REGULATION = "Regulation (EU) 2024/1689"

LANGUAGES = {
    "de": {
        "accept_language": "deu",
        "expected_lg": "DE",
        "expected_version": "001.002",
        "expected_consleg_date": "20260929",
        "expected_last_mod": "20260929",
    },
    "en": {
        "accept_language": "eng",
        "expected_lg": "EN",
        "expected_version": "001.001",
        "expected_consleg_date": "20260715",
        "expected_last_mod": "20260724",
    },
}

CELLAR_URL = f"https://publications.europa.eu/resource/celex/{CELEX}"
ALLOWED_HOSTS = {"publications.europa.eu"}


class DownloadError(RuntimeError):
    pass


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()



def classify_payload(data: bytes) -> str | None:
    """Classify a small payload without treating an empty HTTP 202 as success."""
    import io

    if data.startswith(b"PK\x03\x04") and zipfile.is_zipfile(io.BytesIO(data)):
        return "zip"

    try:
        root = ET.fromstring(data)
        root_name = root.tag.split("}")[-1].upper()
        if root_name in {"DOC", "CONS.ACT", "FMX"}:
            return "xml"
    except ET.ParseError:
        pass

    sample = data[:4096].lstrip().lower()
    if sample.startswith(b"<!doctype html") or b"<html" in sample:
        return "html"
    return None


def request_zip(language: str, timeout: int = 90) -> tuple[bytes, str, int, str]:
    headers = {
        "Accept": "application/zip;mtype=fmx4",
        "Accept-Language": LANGUAGES[language]["accept_language"],
        "User-Agent": "ReguLens/0.1 (research prototype; official EUR-Lex/CELLAR source)",
    }
    request = urllib.request.Request(CELLAR_URL, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = response.read()
            final_url = response.geturl()
            status = response.status
            content_type = response.headers.get("Content-Type", "")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise DownloadError(f"CELLAR request failed for {language.upper()}: {exc}") from exc

    host = (urlparse(final_url).hostname or "").lower()
    if host not in ALLOWED_HOSTS:
        raise DownloadError(f"Unexpected redirect host {host!r}: {final_url}")
    if not (200 <= status < 300):
        raise DownloadError(f"Unexpected HTTP status {status} for {final_url}")
    if not payload:
        raise DownloadError(f"CELLAR returned an empty body for {language.upper()}")
    if "zip" not in content_type.lower() or not zipfile.is_zipfile(__import__("io").BytesIO(payload)):
        raise DownloadError(
            f"CELLAR response is not a ZIP (HTTP {status}, Content-Type={content_type!r}, "
            f"bytes={len(payload)})"
        )
    return payload, final_url, status, content_type


def read_formex_zip(payload: bytes, language: str) -> tuple[list[dict], dict]:
    expected = LANGUAGES[language]
    records: list[dict] = []
    summary = {
        "zip_integrity": "PASS",
        "xml_file_count": 0,
        "document_language": None,
        "root": None,
        "consleg_ref": None,
        "consleg_date": None,
        "date_last_mod": None,
        "prod_seq": None,
        "start_date": None,
        "original_celex": None,
        "regulation_title_found": False,
    }

    import io
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        bad_member = archive.testzip()
        if bad_member:
            raise DownloadError(f"Corrupt ZIP member: {bad_member}")

        xml_members = [
            item for item in archive.infolist()
            if not item.is_dir() and item.filename.lower().endswith(".xml")
        ]
        if not xml_members:
            raise DownloadError(f"{language.upper()} ZIP contains no XML files")

        for member in xml_members:
            data = archive.read(member)
            try:
                root = ET.fromstring(data)
            except ET.ParseError as exc:
                raise DownloadError(f"Invalid XML {member.filename}: {exc}") from exc

            root_name = root.tag.split("}")[-1]
            text = data.decode("utf-8", errors="replace")
            records.append({
                "archive_member": member.filename,
                "size_bytes": len(data),
                "sha256": sha256(data),
                "root": root_name,
            })

            if root_name == "CONS.ACT":
                info = root.find("INFO.CONSLEG")
                if info is None:
                    raise DownloadError(f"CONS.ACT lacks INFO.CONSLEG: {member.filename}")

                attrs = info.attrib
                lg_nodes = root.findall(".//LG.DOC")
                languages = {node.text for node in lg_nodes if node.text}
                if expected["expected_lg"] not in languages:
                    raise DownloadError(
                        f"Language mismatch in {member.filename}: found {languages}"
                    )

                consleg_ref = attrs.get("CONSLEG.REF")
                consleg_date = attrs.get("CONSLEG.DATE")
                date_last_mod = attrs.get("DATE.LAST.MOD")
                prod_seq = attrs.get("PROD.SEQ", "")
                start_date = attrs.get("START.DATE")
                version = ".".join(prod_seq.split(".")[:2]) if prod_seq else None

                if consleg_ref != "2024R1689":
                    raise DownloadError(f"Unexpected CONSLEG.REF: {consleg_ref}")
                if version != expected["expected_version"]:
                    raise DownloadError(
                        f"{language.upper()} version mismatch: expected "
                        f"{expected['expected_version']}, got {prod_seq}"
                    )
                if consleg_date != expected["expected_consleg_date"]:
                    raise DownloadError(
                        f"{language.upper()} CONSLEG.DATE mismatch: expected "
                        f"{expected['expected_consleg_date']}, got {consleg_date}"
                    )
                if date_last_mod != expected["expected_last_mod"]:
                    raise DownloadError(
                        f"{language.upper()} DATE.LAST.MOD mismatch: expected "
                        f"{expected['expected_last_mod']}, got {date_last_mod}"
                    )
                if start_date != "20260727":
                    raise DownloadError(f"Unexpected START.DATE: {start_date}")

                summary.update({
                    "root": root_name,
                    "document_language": expected["expected_lg"],
                    "consleg_ref": consleg_ref,
                    "consleg_date": consleg_date,
                    "date_last_mod": date_last_mod,
                    "prod_seq": prod_seq,
                    "start_date": start_date,
                    "original_celex": ORIGINAL_CELEX,
                    "regulation_title_found": (
                        "Regulation (EU) 2024/1689" in text
                        or "Verordnung (EU) 2024/1689" in text
                    ),
                })

        summary["xml_file_count"] = len(records)

        if summary["root"] is None:
            raise DownloadError(f"{language.upper()} ZIP contains no CONS.ACT Formex XML")
        if not summary["regulation_title_found"]:
            # The legal title may be encoded across Formex tags; CELEX + CONSLEG
            # identity and language/version checks remain the stronger test.
            summary["title_check"] = "TITLE STRING NOT FOUND IN SINGLE XML MEMBER"
        else:
            summary["title_check"] = "PASS"

    return records, summary


def load_manifest() -> dict:
    path = RAW / "manifest.json"
    if not path.exists():
        return {
            "schema_version": 2,
            "project": "ReguLens",
            "documents": [],
            "failures": [],
        }
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DownloadError(f"Cannot read existing manifest safely: {exc}") from exc
    if not isinstance(data, dict):
        raise DownloadError("Existing manifest root must be a JSON object")
    data.setdefault("documents", [])
    data.setdefault("failures", [])
    data["schema_version"] = 2
    return data


def write_manifest(manifest: dict) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    target = RAW / "manifest.json"
    temp = target.with_suffix(".json.tmp")
    temp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(target)


def save_file(path: Path, payload: bytes, force: bool) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    digest = sha256(payload)
    if path.exists():
        existing_digest = sha256(path.read_bytes())
        if existing_digest != digest and not force:
            raise DownloadError(
                f"Refusing to overwrite {path}; existing SHA256 differs. "
                "Review files and use --force only if replacement is intended."
            )
    if not path.exists() or sha256(path.read_bytes()) != digest:
        path.write_bytes(payload)
    return {
        "path": path.relative_to(ROOT).as_posix(),
        "size_bytes": len(payload),
        "sha256": digest,
    }


def download_language(language: str, force: bool) -> dict:
    print(f"\n========== {language.upper()} ==========")
    payload, final_url, status, content_type = request_zip(language)
    xml_records, xml_summary = read_formex_zip(payload, language)

    version = LANGUAGES[language]["expected_version"]
    base = f"Regulation_EU_2024_1689_{language.upper()}_{CELEX}_{version}"
    language_dir = RAW / language
    zip_record = save_file(language_dir / f"{base}.fmx4.zip", payload, force)

    extracted_records = []
    with zipfile.ZipFile(__import__("io").BytesIO(payload)) as archive:
        for record in xml_records:
            member = record["archive_member"]
            output = language_dir / "formex" / Path(member).name
            extracted_records.append(save_file(output, archive.read(member), force))

    print(f"HTTP: {status}")
    print(f"Content-Type: {content_type}")
    print(f"Final URL: {final_url}")
    print(f"ZIP bytes: {len(payload)}")
    print(f"ZIP SHA256: {zip_record['sha256']}")
    print(f"Formex version: {xml_summary['prod_seq']}")
    print(f"CONSLEG.DATE: {xml_summary['consleg_date']}")
    print(f"DATE.LAST.MOD: {xml_summary['date_last_mod']}")
    print(f"START.DATE: {xml_summary['start_date']}")
    print(f"XML files: {len(extracted_records)}")

    return {
        "celex": CELEX,
        "original_celex": ORIGINAL_CELEX,
        "regulation": REGULATION,
        "language": language,
        "accept_language": LANGUAGES[language]["accept_language"],
        "language_version": version,
        "consolidation_start_date": "2026-07-27",
        "formex_consleg_date": xml_summary["consleg_date"],
        "formex_last_modified_date": xml_summary["date_last_mod"],
        "formex_prod_seq": xml_summary["prod_seq"],
        "publication_date": "2024-07-12",
        "downloaded_at_utc": utc_now(),
        "request_url": CELLAR_URL,
        "source_url": final_url,
        "http_status": status,
        "content_type": content_type,
        "retrieval_method": "CELLAR content negotiation: Accept application/zip;mtype=fmx4",
        "format": "FMX4 ZIP with Formex XML",
        "validation": xml_summary,
        "files": [zip_record, *extracted_records],
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Download and validate official EU AI Act Formex ZIPs from CELLAR."
    )
    parser.add_argument("--force", action="store_true", help="Replace differing existing files.")
    args = parser.parse_args()

    manifest = load_manifest()
    manifest["last_download_run_at_utc"] = utc_now()
    manifest["source_policy"] = (
        "Official EUR-Lex/CELLAR only; no third-party legal datasets."
    )
    manifest["target_celex"] = CELEX

    documents = manifest["documents"]
    failures = []

    for language in ("de", "en"):
        try:
            record = download_language(language, args.force)
            # Replace only the matching language + CELEX entry, preserving unrelated records.
            documents = [
                item for item in documents
                if not (item.get("language") == language and item.get("celex") == CELEX)
            ]
            documents.append(record)
            print(f"[{language}] SUCCESS: verified official Formex archive")
        except Exception as exc:
            message = f"{type(exc).__name__}: {exc}"
            failures.append({
                "language": language,
                "celex": CELEX,
                "failed_at_utc": utc_now(),
                "error": message,
            })
            print(f"[{language}] FAILED: {message}", file=sys.stderr)

    manifest["documents"] = documents
    manifest["failures"] = failures
    write_manifest(manifest)
    print(f"\nManifest: {RAW / 'manifest.json'}")

    if failures:
        print("At least one language failed. Failed records are not marked as successful.")
        return 1
    print("Both languages downloaded, validated, extracted, and recorded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
