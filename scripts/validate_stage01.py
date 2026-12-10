from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from regulens.config import load_settings
from download_sources import CELEX, LANGUAGES, read_formex_zip, sha256

RAW = ROOT / "data" / "raw"


def fail(message: str) -> None:
    raise RuntimeError(message)


def verify_document(language: str, record: dict) -> list[str]:
    expected = LANGUAGES[language]
    errors: list[str] = []

    if record.get("celex") != CELEX:
        errors.append(f"{language}: manifest CELEX mismatch")
    if record.get("language") != language:
        errors.append(f"{language}: manifest language mismatch")
    if record.get("language_version") != expected["expected_version"]:
        errors.append(f"{language}: manifest language_version mismatch")
    validation_meta = record.get("validation", {})
    if validation_meta.get("xml_file_count") != 2:
        errors.append(
            f"{language}: manifest validation.xml_file_count should be 2; "
            f"got {validation_meta.get('xml_file_count')!r}. "
            "Run the corrected downloader once to refresh manifest metadata."
        )

    file_records = record.get("files", [])
    zip_records = [item for item in file_records if item.get("path", "").lower().endswith(".zip")]
    if len(zip_records) != 1:
        errors.append(f"{language}: expected exactly one ZIP record, found {len(zip_records)}")
        return errors

    zip_record = zip_records[0]
    zip_path = (ROOT / zip_record["path"]).resolve()
    if not zip_path.is_relative_to(ROOT.resolve()):
        errors.append(f"{language}: ZIP path escapes project root")
        return errors
    if not zip_path.is_file():
        errors.append(f"{language}: ZIP file missing: {zip_record['path']}")
        return errors

    zip_bytes = zip_path.read_bytes()
    actual_digest = sha256(zip_bytes)
    if actual_digest != zip_record.get("sha256"):
        errors.append(f"{language}: ZIP SHA256 mismatch")
    if len(zip_bytes) != zip_record.get("size_bytes"):
        errors.append(f"{language}: ZIP size mismatch")

    try:
        with zipfile.ZipFile(zip_path) as archive:
            bad = archive.testzip()
            if bad:
                errors.append(f"{language}: corrupt ZIP member: {bad}")
            members = [
                name for name in archive.namelist()
                if name.lower().endswith(".xml")
            ]
            if len(members) != 2:
                errors.append(f"{language}: expected 2 XML members in ZIP, found {len(members)}")
            for member in members:
                try:
                    ET.fromstring(archive.read(member))
                except ET.ParseError as exc:
                    errors.append(f"{language}: XML parse failed for {member}: {exc}")
    except (OSError, zipfile.BadZipFile) as exc:
        errors.append(f"{language}: cannot read ZIP: {exc}")
        return errors

    try:
        xml_records, summary = read_formex_zip(zip_bytes, language)
        if summary.get("xml_file_count") != 2 or len(xml_records) != 2:
            errors.append(f"{language}: Formex XML count is not 2")
        if summary.get("prod_seq") != record.get("formex_prod_seq"):
            errors.append(f"{language}: PROD.SEQ differs from manifest")
        if summary.get("consleg_date") != record.get("formex_consleg_date"):
            errors.append(f"{language}: CONSLEG.DATE differs from manifest")
        if summary.get("date_last_mod") != record.get("formex_last_modified_date"):
            errors.append(f"{language}: DATE.LAST.MOD differs from manifest")
    except Exception as exc:
        errors.append(f"{language}: Formex metadata validation failed: {exc}")

    # Check every extracted file listed in the manifest, not only the archive.
    extracted_records = [
        item for item in file_records
        if item.get("path", "").lower().endswith(".xml")
    ]
    if len(extracted_records) != 2:
        errors.append(f"{language}: expected 2 extracted XML records, found {len(extracted_records)}")

    for item in extracted_records:
        path = (ROOT / item["path"]).resolve()
        if not path.is_relative_to(ROOT.resolve()):
            errors.append(f"{language}: XML path escapes project root: {item['path']}")
            continue
        if not path.is_file():
            errors.append(f"{language}: extracted XML missing: {item['path']}")
            continue
        data = path.read_bytes()
        if sha256(data) != item.get("sha256"):
            errors.append(f"{language}: extracted XML SHA256 mismatch: {item['path']}")
        if len(data) != item.get("size_bytes"):
            errors.append(f"{language}: extracted XML size mismatch: {item['path']}")
        try:
            ET.fromstring(data)
        except ET.ParseError as exc:
            errors.append(f"{language}: extracted XML parse failed: {item['path']}: {exc}")

    return errors


def main() -> int:
    settings = load_settings(ROOT)
    resolved = settings["llm"]["resolved"]
    print("Config:", settings["project"]["name"], resolved["provider"])
    print("API key configured:", resolved["api_key_configured"])

    manifest_path = RAW / "manifest.json"
    if not manifest_path.is_file():
        print("Manifest: FAIL (missing)")
        return 1

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Manifest: FAIL ({exc})")
        return 1

    print("Manifest:", "PASS" if manifest.get("target_celex") == CELEX else "FAIL")
    docs = {
        item.get("language"): item
        for item in manifest.get("documents", [])
        if item.get("celex") == CELEX
    }

    errors = []
    for language in settings["project"]["supported_languages"]:
        if language not in docs:
            errors.append(f"{language}: no matching document record in manifest")
            continue
        errors.extend(verify_document(language, docs[language]))
        if not any(error.startswith(f"{language}:") for error in errors):
            print(f"Official Formex {language.upper()}: PASS")
        else:
            print(f"Official Formex {language.upper()}: FAIL")

    if any(record.get("language") in settings["project"]["supported_languages"]
           for record in manifest.get("failures", [])):
        print("Manifest failures:", len(manifest["failures"]))
        errors.append("manifest contains failed download records")

    print("Network: not re-requested; official CELLAR source URLs are preserved in manifest.")
    env_result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check_environment.py")],
        check=False,
    )
    print("Environment/GPU checker exit code:", env_result.returncode)

    if errors:
        print("\nValidation errors:")
        for error in errors:
            print(" -", error)
    success = not errors and env_result.returncode == 0
    print("\nStage 01 validation:", "PASS" if success else "FAIL")
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
