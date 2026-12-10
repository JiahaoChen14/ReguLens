"""Import verified official CELLAR FMX4 responses staged with their HTTP headers."""
import io
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse

from download_sources import DownloadError, RAW, ROOT, STAGING, load_manifest, sha256, write_manifest

URL = "https://publications.europa.eu/resource/celex/32024R1689"
ELI = "http://data.europa.eu/eli/reg/2024/1689/oj"


def put(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as stream:
            stream.write(content)
    except FileExistsError:
        if path.read_bytes() != content:
            raise DownloadError(f"Existing source differs: {path}")


def inspect(language, tag):
    stem = STAGING / f"original_{tag}"
    payload = stem.with_suffix(".zip").read_bytes()
    headers = stem.with_suffix(".headers").read_text(encoding="ascii")
    responses = re.split(r"(?m)(?=^HTTP/)", headers.strip())
    final = responses[-1]
    status = int(final.split()[1])
    urls = re.findall(r"^Location:\s*(\S+)", headers, re.M | re.I)
    date = re.search(r"^Date:\s*(.+)", final, re.M | re.I)
    if status != 200 or not urls or any(urlparse(url).hostname != "publications.europa.eu" for url in urls):
        raise DownloadError(f"Unverified CELLAR response: {language}")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        if archive.testzip():
            raise DownloadError("Corrupt FMX4")
        files = {name: archive.read(name) for name in archive.namelist()}
    if not all(name == Path(name).name and name.endswith(".xml") for name in files):
        raise DownloadError("Unexpected FMX4 member path or type")
    roots = {name: ET.fromstring(data) for name, data in files.items()}
    descriptor, = (r for r in roots.values() if r.tag == "DOC")
    pub = descriptor.find("PUBLICATION.REF")
    toc = roots[pub.attrib["FILE"]]
    if (descriptor.find("BIB.DOC/NO.ELI").get("ID") != ELI
            or toc.findtext("OJ/BIB.OJ/NO.DOC/YEAR") != "2024"
            or toc.findtext("OJ/BIB.OJ/NO.DOC/NO.CURRENT") != "1689"
            or toc.findtext("OJ/BIB.OJ/LG.OJ") != language.upper()
            or toc.find("OJ/BIB.OJ/DATE").get("ISO") != "20240712"
            or descriptor.findtext("FMX/DOC.MAIN.PUB/LG.DOC") != language.upper()
            or pub.find("DATE").get("ISO") != "20240712"):
        raise DownloadError(f"Original document identity mismatch: {language}")
    main = descriptor.find("FMX/DOC.MAIN.PUB/REF.PHYS").attrib["FILE"]
    annexes = [x.attrib["FILE"] for x in descriptor.findall("FMX/DOC.SUB.PUB/REF.PHYS")]
    legal_files = [main, *annexes]
    if set(legal_files) != {name for name, r in roots.items() if r.tag in {"ACT", "ANNEX"}}:
        raise DownloadError("Formex descriptor does not account for all legal XML")
    for name in legal_files:
        r = roots[name]
        if r.tag != ("ACT" if name == main else "ANNEX") or r.findtext("BIB.INSTANCE/LG.DOC") != language.upper():
            raise DownloadError(f"Unexpected Formex language or root: {name}")
    numbers = [x.findtext("NP/NO.P").strip("()") for x in roots[main].findall("PREAMBLE/GR.CONSID/CONSID")]
    if numbers != list(map(str, range(1, 181))):
        raise DownloadError(f"Unexpected recital sequence: {language}")
    directory = RAW / language / "original"
    def entry(name, data, role):
        return dict(path=(directory / name).relative_to(ROOT).as_posix(), sha256=sha256(data),
                    size_bytes=len(data), role=role)
    version = "OJ-2024-07-12"
    record = dict(celex="32024R1689", original_celex="32024R1689", language=language,
                  accept_language=tag, language_version=version, document_kind="original",
                  publication_date="2024-07-12", format="Formex XML (FMX4 ZIP)", http_status=status,
                  content_type="application/zip", request_url=URL, source_url=urls[-1],
                  downloaded_at_utc=parsedate_to_datetime(date[1]).isoformat(),
                  download_time_source="HTTP Date", retrieval_method="CELLAR content negotiation",
                  files=[entry(stem.name + ".zip", payload, "archive"),
                         entry(stem.name + ".headers", headers.encode("ascii"), "http_headers"),
                         *(entry(n, data, "legal_xml" if n in legal_files else "metadata_xml")
                           for n, data in sorted(files.items()))],
                  legal_files=[(directory / n).relative_to(ROOT).as_posix() for n in legal_files])
    return record, directory, {stem.name + ".zip": payload, stem.name + ".headers": headers.encode("ascii"), **files}


def main():
    record, directory, files = inspect("en", "eng")
    manifest = load_manifest()
    for name, data in files.items():
        put(directory / name, data)
    manifest["original_documents"] = [
        item for item in manifest.get("original_documents", [])
        if (item["language"], item["celex"]) != ("en", record["celex"])
    ] + [record]
    write_manifest(manifest)
    print("Imported the verified English original Formex source (180 recitals).")


if __name__ == "__main__":
    try:
        main()
    except (DownloadError, OSError, ValueError, ET.ParseError, zipfile.BadZipFile) as exc:
        sys.exit(str(exc))
