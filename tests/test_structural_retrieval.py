"""Verify structural boundaries, source locations, deduplication and citation IDs."""
import hashlib
import json
from pathlib import Path
import sys
from threading import Barrier
from types import SimpleNamespace
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from regulens.agent import ReguLensAgent
from regulens.dual_retrieval import _candidate_pool, _index_lanes, select_evidence
from regulens.retrieval_data import Corpus, contextual_text
from regulens.retrieval_targets import question_targets
from regulens.rrf import Candidate
from regulens.structural_chunks import make_structural_chunks


class StructuralRetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        corpus = Corpus.active()
        cls.atoms = {row["chunk_id"]: row for row in corpus.chunks()}
        with (corpus.path / "legal_nodes.jsonl").open(encoding="utf-8") as stream:
            cls.nodes = [row for line in stream if (row := json.loads(line))["language"] == "en"]
        cls.passages = make_structural_chunks(cls.atoms.values(), cls.nodes, len, 3200)

    def test_list_boundaries_repeat_the_lead(self):
        path = "document:1/enacting_terms:1/chapter:II/article:5/paragraph:1"
        groups = make_structural_chunks(self.atoms.values(), self.nodes, len, 1100)
        chunks = sorted((row for row in groups if row["structure_path"] == path),
                        key=lambda row: row["chunk_index"])
        self.assertGreater(len(chunks), 1)
        lead = chunks[0]["atomic_chunk_ids"][0]
        self.assertTrue(any(row["atomic_chunk_ids"][0] == lead for row in chunks[1:]))
        self.assertTrue(all(row["title"] and row["article"] == "5" and row["paragraph"] == "1"
                            for row in chunks))
        for row in chunks:
            if len(row["atomic_chunk_ids"]) > 1:
                self.assertLessEqual(len(contextual_text(row)), 1100)
            self.assertEqual(row["chunk_count"], len(chunks))

    def test_each_source_span_matches_formex_and_atomic_evidence(self):
        segments = {seg["segment_id"]: seg for node in self.nodes for seg in node["text_segments"]}
        source_files = {row["source_file"] for row in self.passages}
        raw = {path: "".join(ElementTree.parse(ROOT / path).getroot().itertext()) for path in source_files}
        seen = set()
        for row in self.passages:
            atoms = [self.atoms[cid] for cid in row["atomic_chunk_ids"]]
            seen.update(row["atomic_chunk_ids"])
            self.assertEqual(row["source_segment_ids"], [sid for atom in atoms for sid in atom["source_segment_ids"]])
            self.assertEqual(row["text"], "\n\n".join(atom["text"] for atom in atoms))
            for atom in atoms:
                self.assertEqual((row["celex"], row["document_version"], row["source_file"]),
                                 (atom["celex"], atom["document_version"], atom["source_file"]))
                self.assertTrue(atom["structure_path"] == row["structure_path"]
                                or atom["structure_path"].startswith(row["structure_path"] + "/"))
            parts = []
            for span in row["source_spans"]:
                segment = segments[span["segment_id"]]
                self.assertEqual(span["xml_locations"], segment["xml_locations"])
                parts.append(raw[row["source_file"]][span["start"]:span["end"]])
                self.assertEqual(parts[-1], segment["raw_text"])
            self.assertEqual("".join(parts), row["raw_text"])
            self.assertEqual(hashlib.sha256(row["raw_text"].encode()).hexdigest(), row["source_hash"])
        self.assertEqual(seen, self.atoms.keys())
        self.assertEqual(len(self.passages), len({row["chunk_id"] for row in self.passages}))

    def test_dual_index_uses_one_slot_for_contained_atomic_evidence(self):
        structural = next(row for row in self.passages if len(row["atomic_chunk_ids"]) > 1)
        atom = self.atoms[structural["atomic_chunk_ids"][0]]
        first = Candidate(atom, dense_rank=1, rrf_rank=1, rrf_score=0.03)
        second = Candidate(structural, bm25_rank=7, rrf_rank=3, rrf_score=0.01)
        only, = _candidate_pool([[("atomic", "q1", first)], [("structural", "q2", second)]])
        self.assertEqual(only.chunk["chunk_id"], structural["chunk_id"])
        self.assertEqual({source["index"] for source in only.chunk["index_sources"]}, {"atomic", "structural"})
        self.assertEqual(only.chunk["index_sources"][1]["bm25_rank"], 7)

    def test_final_budget_and_atomic_citation_projection(self):
        row = next(row for row in self.passages if len(row["atomic_chunk_ids"]) > 1)
        tokenizer = SimpleNamespace(encode=lambda text, **_: SimpleNamespace(ids=text.split()))
        kept, tokens = select_evidence([row, row, dict(row, chunk_id="large", atomic_chunk_ids=["new"],
                                                      text="token " * 4096)], tokenizer, 10)
        self.assertEqual(kept, [row])
        self.assertEqual(tokens, len(row["text"].split()))
        agent = ReguLensAgent.__new__(ReguLensAgent)
        agent.retriever = SimpleNamespace(config=SimpleNamespace(structural=SimpleNamespace(enabled=True)))
        agent.evidence = SimpleNamespace(get_chunk=self.atoms.__getitem__)
        state = {"merged_chunks": kept, "coverage_assessments": [{"supporting_chunk_ids": [row["chunk_id"]]}]}
        self.assertEqual([atom["chunk_id"] for atom in agent._answer_evidence(state)], row["atomic_chunk_ids"])

    def test_indexes_search_concurrently_with_one_query_vector(self):
        barrier = Barrier(2, timeout=5)
        calls = []

        def encode(texts):
            calls.extend(texts)
            return [[1]]

        def dense(chunk, score):
            def search(vector, limit, filters):
                barrier.wait()
                return [({"chunk_id": chunk}, score)]
            return SimpleNamespace(embedder=SimpleNamespace(encode=encode), search_vector=search)

        bm25 = SimpleNamespace(search=lambda *args: [])
        engine = SimpleNamespace(config=SimpleNamespace(rrf_k=60), _dense=dense("a", 0.11),
                                 _bm25=bm25, _structural_dense=dense("b", 0.98), _structural_bm25=bm25)
        request = dict(dense_query="question", sparse_query="question")
        lanes, trace = _index_lanes(engine, {"q1": request, "q2": request}, {})
        self.assertEqual(calls, ["question"])
        self.assertEqual([[entry.chunk["chunk_id"] for _, _, entry in lane] for lane in lanes],
                         [["a", "b"], ["a", "b"]])
        self.assertEqual(trace["q1"]["structural"][0]["dense_score"], 0.98)

    def test_targets_exclude_other_objectives_and_fall_back_on_single_question(self):
        two = question_targets("A company operates a model. Is it regulated, and who must the company inform?")
        self.assertEqual(two, ["A company operates a model. Is it regulated",
                               "A company operates a model. who must the company inform"])
        self.assertEqual(question_targets("Is the company regulated?"), [])


if __name__ == "__main__":
    unittest.main()
