from __future__ import annotations

import io
import sys
import unittest
import zipfile
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from regulens.config import load_settings
from download_sources import classify_payload, read_formex_zip, sha256


class TextParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        if data.strip():
            self.parts.append(data.strip())


def make_formex_zip(language: str) -> bytes:
    metadata = {
        "de": ("DE", "001.002.0", "20260929", "20260929"),
        "en": ("EN", "001.001.0", "20260715", "20260724"),
    }
    lg, seq, consleg_date, last_mod = metadata[language]
    main_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<CONS.ACT>
  <INFO.CONSLEG CONSLEG.REF="2024R1689"
    CONSLEG.DATE="{consleg_date}"
    DATE.LAST.MOD="{last_mod}"
    PROD.SEQ="{seq}"
    START.DATE="20260727"/>
  <CONS.DOC><LG.DOC>{lg}</LG.DOC></CONS.DOC>
  <TITLE>Regulation (EU) 2024/1689</TITLE>
</CONS.ACT>""".encode("utf-8")
    doc_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<DOC><LG.OJ>{lg}</LG.OJ><NO.CELEX>32024R1689</NO.CELEX></DOC>""".encode("utf-8")

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("act.doc.xml", doc_xml)
        archive.writestr("act.xml", main_xml)
    return buffer.getvalue()


class Stage01Tests(unittest.TestCase):
    def test_config(self):
        settings = load_settings(ROOT)
        self.assertEqual(settings["project"]["name"], "ReguLens")
        self.assertIn(settings["llm"]["resolved"]["provider"], {"openai_compatible", "ollama"})
        self.assertNotIn("api_key", settings["llm"]["resolved"])

    def test_xml(self):
        root = ET.fromstring(b"<root><Article>Article 1</Article></root>")
        self.assertEqual(root.findtext("Article"), "Article 1")

    def test_html(self):
        parser = TextParser()
        parser.feed("<html><body><p>AI Act</p></body></html>")
        self.assertIn("AI Act", parser.parts)

    def test_sha256(self):
        self.assertEqual(
            sha256(b"abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )

    def test_html_classification(self):
        self.assertEqual(
            classify_payload(b"<!doctype html><html><body>ok</body></html>"),
            "html",
        )

    def test_formex_zip_classification(self):
        self.assertEqual(classify_payload(make_formex_zip("de")), "zip")

    def test_formex_xml_classification(self):
        self.assertEqual(classify_payload(b"<CONS.ACT><INFO.CONSLEG/></CONS.ACT>"), "xml")

    def test_de_formex_metadata(self):
        records, summary = read_formex_zip(make_formex_zip("de"), "de")
        self.assertEqual(len(records), 2)
        self.assertEqual(summary["xml_file_count"], 2)
        self.assertEqual(summary["document_language"], "DE")
        self.assertEqual(summary["prod_seq"], "001.002.0")
        self.assertEqual(summary["consleg_date"], "20260929")

    def test_en_formex_metadata(self):
        records, summary = read_formex_zip(make_formex_zip("en"), "en")
        self.assertEqual(len(records), 2)
        self.assertEqual(summary["xml_file_count"], 2)
        self.assertEqual(summary["document_language"], "EN")
        self.assertEqual(summary["prod_seq"], "001.001.0")
        self.assertEqual(summary["consleg_date"], "20260715")


if __name__ == "__main__":
    unittest.main()
