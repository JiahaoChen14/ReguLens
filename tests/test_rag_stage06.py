import sys
import unittest
from pathlib import Path
from unittest.mock import Mock
from xml.etree.ElementTree import fromstring

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from regulens.reranker import ce_query
from regulens.retrieval_experiments import (
    neighbors,
    channel_reservation,
    english_tokens,
    fuse_lists,
    query_bundle,
    reserve_targets,
    structure_text,
)
from regulens.text_renderer import display, events, locators, raw_text


class Stage06Tests(unittest.TestCase):
    def test_render_formex_script_preserves_raw_and_tail(self):
        node = fromstring('<P>10<HT TYPE="SUP">25</HT> and x<HT TYPE="SUB">i+1</HT>.</P>')
        self.assertEqual(display(events(node, locators(node))), "10^25 and x_(i+1).")
        self.assertEqual(raw_text(node), "1025 and xi+1.")

    def test_ce_input(self):
        self.assertEqual(ce_query("target", "whole", "target_query"), "target")
        self.assertEqual(ce_query("target", "whole", "global_query"), "whole")
        self.assertEqual(ce_query("target", "whole", "target_plus_original"), "target\nwhole")
        with self.assertRaises(ValueError):
            ce_query("target", "whole", "typo")

    def test_stem_preserves_coordinates_and_acronyms(self):
        try:
            import snowballstemmer
        except ImportError:
            self.skipTest("Install optional Stage 06 snowballstemmer dependency")
        self.assertEqual(english_tokens("providers fines"), english_tokens("provider fine"))
        tokens = english_tokens("AI Annex IV Article 5(1) EU 2024/1689 中文")
        for token in ("ai", "iv", "annex:iv", "article:5:1", "eu:2024/1689", "中文"):
            self.assertIn(token, tokens)

    def test_weighted_rrf_and_channel_seats(self):
        lanes = [["unique", "shared"], ["other", "shared"]]
        self.assertEqual(fuse_lists(lanes, [1, 1])[0], "shared")
        self.assertEqual(fuse_lists(lanes, [100, 1])[0], "unique")
        self.assertEqual(channel_reservation(lanes, 1), ["unique", "other", "shared"])

    def test_target_reservation_deduplicates_and_caps(self):
        self.assertEqual(reserve_targets([["a", "b"], ["a", "c", "d"]], 3, 1), ["a", "c", "b"])

    def test_bundle_returns_channels_per_query(self):
        a, b = Mock(), Mock()
        a.search.side_effect = lambda q, k, f: [({"chunk_id": q}, 1.0)]
        b.search.return_value = [({"chunk_id": "common"}, 1.0)]
        bundle = query_bundle(a, b, "original", ["one", "two"], 20)
        self.assertEqual(set(bundle["union"]), {"common", "one", "two"})
        self.assertEqual([r["dense"] for r in bundle["queries"]], [["one"], ["two"]])

    def test_parent_text_is_bounded_and_body_preserved(self):
        chunk = dict(text="child text", chapter="I", context=[dict(title="Parent", lead_text="x" * 500)])
        self.assertIn("Chapter I", structure_text(chunk, "hierarchy"))
        self.assertTrue(structure_text(chunk, "parent").endswith("child text"))
        self.assertNotIn("x" * 361, structure_text(chunk, "parent"))

    def test_neighbors_charge_budget_and_keep_source(self):
        group = [
            dict(chunk_id=str(i), chunk_index=i, parent_chunk_id="p", source_xml_locator=f"./P[{i+1}]")
            for i in range(5)
        ]
        chunks = {c["chunk_id"]: c for c in group}
        result, source = neighbors(["2", "4", "0"], chunks, {"p": group}, 4)
        self.assertEqual(result, ["2", "1", "3", "4"])
        self.assertEqual(source["1"]["from"], "2")
        self.assertEqual(source["3"]["locator"], "./P[4]")
