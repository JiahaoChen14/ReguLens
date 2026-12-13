import json
import sqlite3
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from regulens.knowledge import (
    ROOT, active_snapshot, build, get_article, get_children,
    get_chunk, get_node, get_paragraph, get_parent, get_references, query,
)
from regulens.knowledge_build import collect, publish
from regulens.legal_references import expressions
from regulens.text_renderer import display, events, locators, raw_text

ORIGINAL = "32024R1689"


class RendererTests(unittest.TestCase):
    def test_exact_unicode_and_display_boundaries(self):
        xml = '<LIST><ITEM><NP><NO.P>(a)</NO.P><TXT><QUOT.START CODE="201E"/>Größe\u00a0– ' \
              'é<QUOT.END CODE="201C"/></TXT></NP></ITEM><ITEM><NP><NO.P>(b)</NO.P>' \
              '<TXT>für KI</TXT></NP></ITEM></LIST>'
        root = ET.fromstring(xml)
        self.assertEqual(raw_text(root), "(a)Größe\u00a0– é(b)für KI")
        result = "(a) „Größe\u00a0– é“\n\n(b) für KI"
        for _ in range(2):
            self.assertEqual(display(events(root, locators(root))), result)

    def test_table_display_and_metadata(self):
        root = ET.fromstring('<TBL COLS="2"><CORPUS><ROW TYPE="HEADER"><CELL COL="1">Code</CELL>'
                             '<CELL COL="2"><IE/></CELL></ROW><ROW><CELL COL="1">A1</CELL>'
                             '<CELL COL="2">Größe</CELL></ROW></CORPUS></TBL>')
        self.assertEqual(display(events(root, locators(root))), "Code\t\n\nA1\tGröße")
        self.assertEqual(raw_text(root), "CodeA1Größe")

    def test_reference_grammar(self):
        for value in ("Article 6(1)(a)", "Artikel 6 Absatz 1 Buchstabe a", "point (a) of paragraph 1 of Article 6"):
            self.assertEqual(next(expressions(value))[1:], ("article", ("6", "1", "a" if "(" not in value or value.startswith("Article") else "(a)", None)))
        self.assertEqual([args[0] for _, _, args in expressions("Articles 5 and 6")], ["5", "6"])
        self.assertEqual(list(expressions("floating point operations, point of contact, this paragraph shall apply (4)")), [])


class KnowledgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.output = Path(temp.name)
        cls.records = build(cls.output)
        cls.db = active_snapshot(cls.output) / "knowledge.sqlite3"

    def read_jsonl(self, name):
        return [json.loads(line) for line in (self.db.parent / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()]

    def test_exact_xml_text_and_number(self):
        for article, paragraph in [("1", "2"), ("6", "1"), ("5", "1")]:
            node, = get_paragraph(self.db, article, paragraph, "en")
            source = ET.parse(ROOT / node["source_file"]).getroot().find(node["source_xml_locator"])
            self.assertEqual(node["raw_text"], "".join(source.itertext()))
            self.assertEqual(node["number"], f"{paragraph}.")
            self.assertTrue(node["rendered_text"].startswith(node["number"]))

    def test_article_3_definitions_and_nested_lists(self):
        article, = get_article(self.db, 3, "en")
        self.assertTrue(article["title"])
        chunks = query(self.db, language="en", article=3)
        definitions = [c for c in chunks if c["unit_type"] == "definition"]
        expected = [*map(str, range(1, 15)), "14a", "14b", *map(str, range(15, 69))]
        self.assertEqual([c["definition"] for c in definitions], expected)
        lead, = [c for c in chunks if c["unit_type"] != "definition"]
        self.assertTrue(lead["text"].startswith("For the purposes of this Regulation"))
        self.assertEqual(query(self.db, article=3, point="14a"), [definitions[14]])
        self.assertLess(max(len(c["text"]) for c in chunks), 1800)
        for c in definitions:
            node = get_node(self.db, c["source_node_id"])
            self.assertEqual(get_parent(self.db, node["node_id"])["node_type"], "subparagraph")
            self.assertEqual(c["text"], node["rendered_text"])
        chunks = query(self.db, language="en", article=5, paragraph=1, point="(c)")
        self.assertTrue(chunks)
        self.assertTrue(any("i)" in c["text"] for c in chunks))
        self.assertTrue(any(c["parent_chunk_id"] for c in chunks))

    def test_annexes_and_tables(self):
        nodes = self.read_jsonl("legal_nodes")
        annex, = [n for n in nodes if n["language"] == "en" and n["celex"] != ORIGINAL
                  and n["node_type"] == "annex" and n["annex"] == "III"]
        self.assertTrue(annex["title"])
        chunks = query(self.db, language="en", annex=3)
        self.assertTrue(all(c["source_node_id"] != annex["node_id"] or c["split_reason"] for c in chunks))
        points = [n for n in nodes if n["structure_path"].startswith(annex["structure_path"] + "/")
                  and n["document_id"] == annex["document_id"] and n["node_type"] == "point"]
        self.assertEqual([n["number_key"] for n in points], list(map(str, range(1, 9))))
        self.assertTrue(get_children(self.db, points[0]["node_id"]))
        tables = [c for c in query(self.db, language="en", annex="XIV") if c["unit_type"] == "table"]
        self.assertEqual(len(tables), 6)
        table = get_node(self.db, tables[0]["source_node_id"])
        rows = get_children(self.db, table["node_id"])
        self.assertEqual(rows[0]["xml_attributes"]["TYPE"], "HEADER")
        self.assertEqual([c["xml_attributes"]["COL"] for c in get_children(self.db, rows[0]["node_id"])], ["1", "2"])
        self.assertIn("\t", table["rendered_text"])
        self.assertEqual(query(self.db, annex="XIV", celex=ORIGINAL), [])

    def test_active_corpus_and_complete_recitals(self):
        records = query(self.db, all_versions=True)
        self.assertEqual({c["language"] for c in records}, {"en"})
        self.assertFalse(query(self.db, language="de", all_versions=True))
        recitals = query(self.db, celex=ORIGINAL)
        self.assertEqual([c["recital"] for c in recitals], list(map(str, range(1, 181))))
        for chunk in recitals:
            self.assertEqual(chunk["unit_type"], "recital")
            self.assertIn("/PREAMBLE[1]/GR.CONSID[1]/CONSID[", chunk["source_xml_locator"])
            node = get_node(self.db, chunk["source_node_id"])
            self.assertIsNone(get_parent(self.db, node["node_id"]))
            self.assertEqual(chunk["text"], node["rendered_text"])
            self.assertEqual(chunk["raw_text"], node["raw_text"])
        self.assertTrue(any(len(c["text"]) > 3200 for c in recitals))
        self.assertEqual(self.read_jsonl("bilingual_mapping"), [])

    def test_references_and_offsets(self):
        nodes = {n["node_id"]: n for n in self.read_jsonl("legal_nodes")}
        refs = self.read_jsonl("legal_references")
        annex_links = [r for r in refs if r["target_node_id"] and nodes[r["target_node_id"]]["annex"] == "III"
                       and nodes[r["source_node_id"]]["article"] == "6"]
        self.assertTrue(annex_links)
        for r in refs:
            node = nodes[r["source_node_id"]]
            segment, = [s for s in node["text_segments"] if s["segment_id"] == r["source_segment_id"]]
            self.assertEqual(segment["raw_text"][r["start_char"]:r["end_char"]], r["reference_text"])
            if r["resolution_status"] == "resolved":
                self.assertEqual(nodes[r["target_node_id"]]["structure_path"], r["target_structure_path"])
        self.assertTrue(any(r["target_celex"] == "32016R0679" and r["reference_type"] == "external"
                            and r["resolution_status"] == "unresolved" for r in refs))
        article_3 = [r for r in refs if nodes[r["source_node_id"]]["article"] == "3"]
        recommendation = [
            r for r in article_3 if r["target_celex"] in {"32003H0361", "32025H1099"} and r["target_kind"] != "act"
        ]
        self.assertEqual(len(recommendation), 2)
        self.assertTrue(all(r["reference_type"] == "external" and r["target_node_id"] is None
                            for r in recommendation))
        self.assertFalse(any("of" in r["target_labels"] for r in article_3))
        self.assertTrue(any(r["resolution_status"] == "ambiguous" for r in refs))
        link = annex_links[0]
        self.assertIn(link, get_references(self.db, link["source_node_id"]))
        self.assertIn(link, get_references(self.db, link["target_node_id"], incoming=True))

    def test_full_source_and_chunk_coverage(self):
        cert = json.loads((self.db.parent / "build_report.json").read_text(encoding="utf-8"))
        self.assertEqual(cert["validation"], "passed")
        sources = {}
        excluded = {entry["source_file"]: entry["deleted_xml_locations"]
                    for doc in cert["statistics"]["documents"] for entry in doc["coverage"]}
        self.assertEqual(sum(map(len, excluded.values())), 4)
        nodes = {n["node_id"]: n for n in self.read_jsonl("legal_nodes")}
        for node in nodes.values():
            path = node["source_file"]
            if path not in sources:
                sources[path] = ET.parse(ROOT / path).getroot()
                # Keep original sibling positions when checking parent text.
                for locator in excluded[path]:
                    sources[path].find(locator).clear()
            element = sources[path].find(node["source_xml_locator"])
            self.assertIsNotNone(element)
            self.assertEqual(node["raw_text"], raw_text(element))
        self.assertFalse(get_paragraph(self.db, 10, 5))
        self.assertTrue(get_paragraph(self.db, 10, 6))
        self.assertTrue(query(self.db, article="4a"))
        for n in nodes.values():
            self.assertNotRegex(n["structure_path"], r"/annex:I/annex_section:a/point:1(?:/|$)|/annex:VIII/annex_section:b/point:[79](?:/|$)")
        self.assertEqual(len(sources), 2)
        by_id = {c["chunk_id"]: c for c in self.read_jsonl("chunks")}
        coverage = Counter(s for c in self.records for s in c["source_segment_ids"])
        for c in self.records:
            self.assertGreater(len(c["text"]), 0)
            if c["parent_chunk_id"]:
                parent = by_id[c["parent_chunk_id"]]
                self.assertFalse(parent["retrievable"])
                self.assertLess(c["chunk_index"], c["chunk_count"])
                self.assertEqual(get_chunk(self.db, parent["chunk_id"]), parent)
        for n in nodes.values():
            if n["node_type"] == "metadata":
                continue
            if n["annex"] or n["recital"] or (n["article"] and (
                n["node_type"] not in {"article", "heading"} or n["paragraph"]
            )):
                for s in n["text_segments"]:
                    if s["raw_text"].strip() or s["text"].strip():
                        self.assertEqual(coverage[s["segment_id"]], 1, n["structure_path"])

    def test_storage_and_stable_rebuild(self):
        expected = [c["chunk_id"] for c in self.records]
        tables, run = collect(1800, 3200)
        self.assertEqual(expected, [c["chunk_id"] for c in tables["chunks"] if c["retrievable"]])
        self.assertEqual(self.read_jsonl("legal_nodes"), tables["legal_nodes"])
        self.assertEqual(self.read_jsonl("legal_references"), tables["legal_references"])
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            for table in ("legal_nodes", "chunks", "bilingual_mapping", "legal_references", "parse_issues"):
                self.assertEqual(self.read_jsonl(table), [json.loads(r[0]) for r in db.execute(
                    f"SELECT data_json FROM {table} ORDER BY rowid")])
        before = active_snapshot(self.output)
        with patch("regulens.knowledge_build.materialize", side_effect=ValueError("validation failed")):
            with self.assertRaises(ValueError):
                publish(self.output, tables, run)
        self.assertEqual(active_snapshot(self.output), before)


if __name__ == "__main__":
    unittest.main()
