"""Verifier-only regressions distilled from the December Dev drafts."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from regulens.agent_retrieval import explicit_locations, matches_location
from regulens.agent_recovery import plan_recovery
from regulens.verifier_locations import claim_references, references
from regulens.agent_schema import AnswerClaim, Citation, EvidenceSupport
from regulens.agent_verifier import CrossReferenceSupport, verify_claims


def citation(article, paragraph, quote):
    return Citation(chunk_id=f"{article}-{paragraph}", article=article, paragraph=paragraph,
                    annex=None, recital=None, celex="02024R1689-20260727",
                    document_version="001.001.0", quote=quote)


DEADLINE = citation("111", "4", "Providers of AI systems shall take the necessary steps "
                    "in order to comply with Article 50(2) by 2 December 2026.")
FINES = citation("99", "6a", "In the case of SMCs, each fine referred to in paragraphs 4 and 5 "
                 "shall be up to the percentages or amount referred therein, whichever is lower.")
COPYRIGHT = citation("53", "1", "(c) identify and comply with a reservation of rights expressed "
                     "pursuant to Article 4(3) of Directive (EU) 2019/790;")
HEALTH = citation("6", "1c", "Risks that do not affect health and safety shall not be considered "
                  "as fulfilling the condition in paragraph 1, point (b).")


class VerifierTests(unittest.TestCase):
    def check_claim(self, text, *citations, use="relation_only", supported=True, eligible=None, changes=None):
        claim = AnswerClaim(section="主要义务", kind="法规规定", text=text,
                            citations=citations, subquery_ids=["q1"])
        rows = {c.chunk_id: dict(c.model_dump(), language="en", retrievable=True,
                                 source_url="test", text=c.quote) for c in citations}
        if changes:
            rows[citations[0].chunk_id].update(changes)
        store = Mock()
        store.get_chunk.side_effect = rows.get

        def assess(stage, payload, schema):
            self.assertEqual(stage, "verify")
            self.assertEqual(payload["claim"], text)
            if "cross_references" in payload:
                self.assertIs(schema, CrossReferenceSupport)
                return schema(supported=supported, reasoning="checked", reference_use=use)
            self.assertIs(schema, EvidenceSupport)
            return schema(supported=supported, reasoning="checked")

        self.assess = Mock(side_effect=assess)
        report, _ = verify_claims([claim], rows.keys() if eligible is None else eligible,
                                  {"q1": "question"}, store, self.assess)
        self.assertEqual(report["passed"], not report["missing_objectives"])
        return report["claims"][0]

    def test_dev_relations_reach_semantic_check(self):
        for case, text, cite, targets in [
            ("a09", "须在期限前遵守第50条第2款。", DEADLINE, [("50", "2")]),
            ("a10", "第99条第4款或第5款规定的罚款取较低者。", FINES, [("99", "4"), ("99", "5")]),
            ("s13", "遵守根据《欧盟第2019/790号指令》第4条第3款表达的权利保留。", COPYRIGHT, [("4", "3")]),
            ("s21", "仍须遵守第49条第2款规定的注册义务。",
             citation("6", "4", "Such provider shall be subject to the registration obligation "
                      "set out in Article 49(2)."), [("49", "2")]),
            ("x03", "该风险不影响健康和安全时，不满足第 6 条第 1 款 b 项的条件。", HEALTH, [("6", "1")]),
            ("x44", "满足第51条第1款(a)项条件时须通知委员会。",
             citation("52", "1", "Where a model meets the condition referred to in Article 51(1), "
                      "point (a), the provider shall notify the Commission."), [("51", "1")]),
            ("x67", "可为第 75(1) 条涵盖的系统设立沙盒。",
             citation("57", "3a", "The AI Office may establish a sandbox for AI systems covered "
                      "by Article 75(1)."), [("75", "1")]),
        ]:
            with self.subTest(case=case):
                row = self.check_claim(text, cite)
                self.assertTrue(row["evidence_support"])
                self.assess.assert_called_once()
                refs = self.assess.call_args.args[1]["cross_references"]
                self.assertEqual([(r["article"], r["number"]) for r in refs], targets)

    def test_equivalent_forms_and_direct_evidence(self):
        target = citation("50", "2", "Providers shall mark outputs.")
        for label in ("第 50(2) 条", "第50条第2款", "第50条第（2）款", "第５０（２）条", "Article 50(2)"):
            with self.subTest(label=label):
                self.assertTrue(self.check_claim(label, DEADLINE)["cross_references"])
                row = self.check_claim(label, DEADLINE, target)
                self.assertTrue(row["evidence_support"])
                self.assertFalse(row["cross_references"])

    def test_wrong_targets_cannot_reach_assessor(self):
        for text, cite in [
            ("第50(3)条", DEADLINE), ("第50条第2a款", DEADLINE), ("第51条第2款", DEADLINE),
            ("第98条第4款", FINES), ("第99条第4款和第7款", FINES),
            ("第99条第4、7款", FINES),
            ("第99条第4款或第7款", FINES),
            ("第101条第1款(a)至(d)项", citation("101", "1", "The Commission may impose fines:")),
            ("第6条第1款(a)项", HEALTH), ("第6(1)(a)条", HEALTH), ("第4条第3款", COPYRIGHT),
            ("第6条第1款", citation("6", "1c", "See paragraph 1 of Article 7.")),
            ("附件四", citation("6", "4", "See Annex III.")),
            ("《2019/791号指令》第4(3)条", COPYRIGHT),
            ("《2019/790号条例》第4(3)条", COPYRIGHT),
            ("《2019/790号指令》第4(3)条", citation("4", "3", "Unrelated.")),
            ("Article 4(3) of Directive (EU) 2019/791", COPYRIGHT),
            ("第50条第2款", citation("111", "4", "See Article 50 and Article 51(2).")),
        ]:
            with self.subTest(text=text):
                row = self.check_claim(text, cite)
                self.assertTrue(row["unmatched_claim_locations"])
                self.assess.assert_not_called()

    def test_repeated_siblings_across_semicolons(self):
        text = "第99条第4款或第5款：第4款规定金额；第5款另有规定；但第4款和第5款均受限制。"
        refs = claim_references(text, [FINES.model_dump()])
        self.assertEqual([(r.article, r.paragraph) for r in refs], [("99", "4"), ("99", "5")] * 3)
        self.assertTrue(self.check_claim(text, FINES)["cross_references"])
        self.assertIsNone(list(references(text))[-1].article)

    def test_explanatory_clause_retains_indirect_targets(self):
        text = "使用第5条禁止的实践，因为第99条第6a款仅适用于第4款和第5款，而题设对应第3款，故适用第3款。"
        penalty = citation("99", "3", "The practices referred to in Article 5.")
        row = self.check_claim(text, penalty, FINES)
        self.assertEqual(row["unmatched_claim_locations"], [])
        self.assertEqual([(r["article"], r["number"], r["citation_index"])
                          for r in row["cross_references"]], [(None, "5", 1), ("99", "4", 2), ("99", "5", 2)])
        self.assertFalse(self.check_claim(text, penalty, FINES, use="unclear")["evidence_support"])
        self.assertTrue(self.check_claim(text, penalty, citation("99", "6a", "No targets."))[
            "unmatched_claim_locations"])
        self.assess.assert_not_called()

    def test_mixed_scope_does_not_guess_from_citations(self):
        source = citation("8", "1", "See Article 7(1), paragraphs 2 and 3.")
        for text in ("第7条第1款和第8条第1款均涉及第2款",
                     "第7条第1款适用，因为第8条第1款也涉及第2款",
                     "Article 7(1) and Article 8(1) refer to paragraph 2",
                     "第8条第1款和第2款；第2款适用时还涉及第3款",
                     "第8条第1款和第2款。第2款另有规定",
                     "第2款另见第8条第1款",
                     "第8条第1款和第2款；第7条第1款和第8条第1款涉及第2款"):
            with self.subTest(text=text):
                row = self.check_claim(text, source)
                self.assertTrue(any(r["article"] is None for r in row["unmatched_claim_locations"]))
                self.assess.assert_not_called()

    def test_ambiguous_location_repair_requests_full_addresses(self):
        text = "第7条与第8条均涉及第2款"
        source = citation("8", "2", "See Article 7.")
        row = self.check_claim(text, source)
        state = {"claims": [{"text": text, "citations": [source.model_dump()], "subquery_ids": ["q1"]}],
                 "sub_queries": [{"subquery_id": "q1"}], "graded_chunks": [], "merged_chunks": []}
        plan = plan_recovery(state, {"claims": [row]}, None, [])
        self.assertIn("逐处写全条号和款号", plan["issues"][0]["instruction"])

    def test_relative_list_cannot_borrow_another_articles_paragraph(self):
        row = self.check_claim("第99条第4款或第5款", citation("99", "4", "A fine."),
                               citation("98", "5", "Another fine."))
        self.assertEqual(row["unmatched_claim_locations"],
                         [{"kind": "paragraph", "number": "5", "article": "99"}])
        self.assess.assert_not_called()

    def test_mixed_direct_and_indirect_evidence_preserves_quote_identity(self):
        row = self.check_claim("第111条第4款规定了遵守第50(2)条的期限。",
                               citation("3", None, "An unrelated definition."), DEADLINE)
        self.assertEqual(row["cross_references"], [
            {"kind": "paragraph", "article": "50", "number": "2", "citation_index": 2}
        ])

    def test_only_the_actual_quote_can_supply_a_mention(self):
        row = self.check_claim("第50(2)条", citation("111", "4", "Providers shall comply."),
                               changes={"text": "Providers shall comply. See Article 50(2)."})
        self.assertTrue(row["unmatched_claim_locations"])
        self.assess.assert_not_called()

    def test_independent_or_ambiguous_target_use_overrides_positive_support(self):
        for use in ("independent_assertion", "unclear"):
            row = self.check_claim("须按期遵守第50条第2款，该款规定必须采用水印技术。", DEADLINE, use=use)
            self.assertFalse(row["evidence_support"])
            self.assertIn(use, row["reasoning"])

    def test_semantic_veto_for_missing_condition_or_bare_number(self):
        for text, cite in [("仅因电磁干扰就不满足第6条第1款(b)项。", HEALTH),
                           ("第50条第2款要求登记。", citation("111", "4", "See Article 50(2)."))]:
            row = self.check_claim(text, cite, supported=False)
            self.assess.assert_called_once()
            self.assertFalse(row["evidence_support"])

    def test_ineligible_quote_never_unlocks_verification(self):
        self.assertFalse(self.check_claim("第50(2)条", DEADLINE, eligible=set())["evidence_support"])
        self.assess.assert_not_called()
        for changes in ({"document_version": "old"}, {"article": "112"}, {"celex": "other"},
                        {"text": "Article 50(2)"}, {"retrievable": False}, {"language": "de"}):
            with self.subTest(changes=changes):
                row = self.check_claim("第50(2)条", DEADLINE, changes=changes)
                self.assertFalse(row["evidence_support"])
                self.assess.assert_not_called()

    def test_inheritance_is_local_and_requires_one_owner(self):
        source = citation("8", "6a", "See paragraphs 2, 3 and 4.")
        for text in ("第8条第6a款规定，仅适用于第2、3和4款。", "Article 8(6a) refers to paragraphs 2 to 4.",
                     "本条第2、3、4款", "Article 8(2), (3) and (4)"):
            with self.subTest(text=text):
                result = self.check_claim(text, source)
                self.assertEqual([r["number"] for r in result["cross_references"]], ["2", "3", "4"])
                self.assertTrue(result["evidence_support"])
        for text in ("第8条第6a款。第2款", "第8条及第7条中提到第2款", "第8条第6a款；第2款",
                     "第2款", "第8条第2款至第5款", "第8条第4至2款"):
            with self.subTest(text=text):
                result = self.check_claim(text, source, citation("7", "2", "Unrelated."))
                self.assertTrue(result["unmatched_claim_locations"])
                self.assess.assert_not_called()

    def test_quote_owners_and_intermediate_numbers(self):
        source = citation("8", "1", "See paragraphs 2 and 4 of Article 7 and paragraph 5 of this Article.")
        self.assertTrue(self.check_claim("第7条第2、4款和第8条第5款", source)["evidence_support"])
        for text in ("第7条第2至4款", "第8条第4款", "第7条第5款"):
            self.assertTrue(self.check_claim(text, source)["unmatched_claim_locations"])
        self.assertEqual([r.article for r in references("Article 7(1), paragraph 2 of Article 9", "8")],
                         ["7", "9"])

    def test_definition_subdivision_is_not_article_wide(self):
        target = citation("3", None, "(b) second")
        source = citation("9", "2", "As defined in Article 3, point (49)(b).")
        for text in ("第3条第(49)项(b)点", "Article 3(49)(b)", "Article 3, Definition 49, point (b)",
                     "point (49)(b) of Article 3", "Article 3, point 49(b)", "Definition 49, point (b)"):
            with self.subTest(text=text):
                loc = explicit_locations(text)[-1]
                self.assertEqual(loc, dict(kind="definition", article="3", number="49", point="b"))
                self.assertTrue(matches_location(dict(article="3", definition="49", text=target.quote), loc))
                self.assertFalse(matches_location(dict(article="3", definition="48", text=target.quote), loc))
                self.assertTrue(self.check_claim(text, source)["cross_references"])
                self.assertTrue(self.check_claim(text, target, changes={"definition": "49"})["evidence_support"])
                self.assertFalse(self.check_claim(text, target, changes={"definition": "48"})["evidence_support"])
        for text in ("第3条第(49)项(a)点", "Article 3(48)(b)", "Article 3(49)(b) and (c)"):
            self.assertTrue(self.check_claim(text, source)["unmatched_claim_locations"])
        self.assertTrue(self.check_claim("第3条第14b项", target, changes={"definition": "14a"})[
            "unmatched_claim_locations"])

    def test_point_must_be_a_heading_in_the_excerpt_and_correct_parent(self):
        target = citation("7", "1", "(b) applicable")
        self.assertTrue(self.check_claim("Article 7(1)(b)", target,
                                         changes={"text": "1.\n\n(b) applicable"})["evidence_support"])
        self.assertFalse(self.check_claim("Article 7(1)(b)", target,
                                          changes={"text": "see point (b) applicable"})["evidence_support"])
        self.assertFalse(self.check_claim("第7条第1款和第2款(b)项", target,
                                          citation("7", "2", "(a) different"))["evidence_support"])
        self.assertFalse(self.check_claim("Article 7(1)(a) to (c)", citation("7", "1", "(a) A;\n(c) C"),
                                          citation("8", "1", "(b) B"))["evidence_support"])

    def test_annex_and_instrument_are_part_of_the_address(self):
        source = citation("9", "2", "See point 2(f) of Annex IV.")
        self.assertTrue(self.check_claim("附件四第2(f)点", source)["cross_references"])
        for text in ("附件四第3(f)点", "附件四第2(a)点", "附件五第2(f)点"):
            self.assertTrue(self.check_claim(text, source)["unmatched_claim_locations"])
        source = citation("3", None, "See point (2) of the Annex to Recommendation (EU) 2025/1099.")
        self.assertTrue(self.check_claim("Recommendation (EU) 2025/1099附件第(2)点", source)["cross_references"])
        self.assertFalse(self.check_claim("Recommendation (EU) 2025/1098附件第(2)点", source)["evidence_support"])

    def test_higher_level_cannot_hide_other_addresses(self):
        for text, target in [
            ("Article 3, points (14a) and (14b)", citation("7", "1", "See Article 3, point (14a).")),
            ("Article 3(49)(b)(ii)", citation("9", "2", "Article 3(49)(b).")),
            ("Articles 7 and 8", citation("7", "1", "Provision.")),
            ("Article 7(1), point (a), of Directive (EU) 2019/790", citation("7", "1", "(a) text")),
            ("Article 7, point (a)", citation("7", "1", "(a) text")),
        ]:
            with self.subTest(text=text):
                self.assertTrue(self.check_claim(text, target)["unmatched_claim_locations"])
                self.assess.assert_not_called()
        self.assertTrue(self.check_claim("point (b) of Article 7(1)", citation("7", "1", "(b) text"))[
            "evidence_support"])

    def test_planning_retains_external_identity_without_matching_domestic_chunk(self):
        location, = explicit_locations("Article 4(3) of Directive (EU) 2019/790")
        self.assertEqual(location["instrument"], "directive2019/790")
        self.assertFalse(matches_location(dict(article="4", paragraph="3"), location))

    def test_no_wildcard_or_external_scope_leakage(self):
        location, = explicit_locations("第4款")
        self.assertFalse(matches_location(dict(article="9", paragraph="4"), location))
        cite = citation("9", "1", "Article 4(3) of Directive (EU) 2019/790, paragraph 5 applies.")
        self.assertFalse(self.check_claim("Article 9(5)", cite)["evidence_support"])
        self.assertFalse(self.check_claim("Article 9(1) and (2)(b)", cite)["evidence_support"])
