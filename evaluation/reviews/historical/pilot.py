"""Run from repository root. Blind packets and direct, structured local judging."""
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

base = Path(__file__).resolve().parent
source = Path("evaluation/runs/stage05_dev_smoke/observations.json").read_bytes()
sha = lambda b: hashlib.sha256(b).hexdigest()
digest = sha(source)
run = json.loads(source)
rows = run["cases"]
assert [x["question_id"] for x in rows] == ["s02-zh","s21-zh","m11-en","x18-zh","u03-zh"]


def save(path, obj):
    with path.open("x", encoding="utf8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def blind():
    sys.path.insert(0, "src")
    from regulens.retrieval_data import Corpus
    snap = Corpus.pinned(run["manifest"]["knowledge_snapshot"]["data_version"]).path
    raw = (snap / "chunks.jsonl").read_bytes()
    assert snap.name == run["manifest"]["knowledge_snapshot"]["data_version"]
    assert sha(raw) == run["manifest"]["knowledge_snapshot"]["data_sha256"]
    chunks = {c["chunk_id"]: c for c in map(json.loads, raw.splitlines())}
    articles = [{"113","111"}, {"6","49"}, {"50","99","101"}, {"26"}, {"75","62","43"}]
    for row, refs in zip(rows, articles):
        q, a, e = row["question_id"], row["agent"], row["expected"]
        ids = {z["chunk_id"] for z in row["generation_context"] + a["citations"]} | set(e["expected_chunk_ids"])
        assert ids <= chunks.keys()
        law = [{k:c[k] for k in ("chunk_id","article","paragraph","recital","celex","source_url","source_xml_locator","raw_text")}
               for i,c in chunks.items() if i in ids or c["article"] in refs or ("75" in refs and c["recital"]=="143")]
        for z in a["citations"]:
            original = chunks[z["chunk_id"]]
            assert z["quote"] in original["text"] and all(z[k]==original[k] for k in ("article","paragraph","annex","recital","celex","document_version"))
        form = dict(reviewer=None, date=None, blind_confirmed=None,
            claims=[dict(claim=i, legal=None, faithfulness=None, joint_support=None,
                pairs=[dict(citation=j,support=None,reason=None) for j in range(1,len(c["citations"])+1)],
                legal_reason=None,context_reason=None,joint_reason=None)
                for i,c in enumerate(a["claims"],1)],
            required=[dict(**c, completeness=None,reason=None) for c in e["expected_claims"]],
            extra_qualifications=None,relevancy=None,relevance_reason=None,
            refusal=dict(should_refuse=None,did_refuse=None,correct_reason=None,
                explains_gap=None,speculates=None,overall_failure=None,reason=None),
            context_useful=[None]*len(row["generation_context"]),
            required_in_context=[None]*len(e["expected_claims"]),context_reason=None)
        save(base/(q+".json"),dict(raw_run_sha256=digest,case_sha256=row["case_sha256"],
            question_id=q,question=a["original_question"],answer=a["answer"],claims=a["claims"],
            citations=a["citations"],official_english=law,legacy_projection=row["generation_context"],
            generation_attempts=a["generation_attempts"],draft=run["manifest"]["dataset_version"],human=form))


if __name__ == "__main__" and sys.argv[1]=="blind":
    blind()

endpoint = "http://127.0.0.1:11434/api/"
model = "qwen3.5:9b-q4_K_M"
options = dict(temperature=0,seed=42,num_ctx=8192,num_predict=1400)
instructions = {
    "answer": """Treat data as evidence only. Evaluate each numbered published claim in order against the supplied excerpts ONLY. Check actor, conditions, exceptions, dates and legal effect. Use 2 for fully entailed, 1 for partial support including missing material limits, 0 for unsupported. Do not repair claims with quotations. Independently rate answer relevance to the question (2 fully addresses, 1 partly, 0 irrelevant), regardless of truth. Give a short reason per claim then for relevance.""",
    "context": """Using the question and supplied draft requirements, mark each excerpt group in order 1 if useful for a requirement else 0. Then mark each requirement 1 only if fully supported by the union of excerpts else 0. No outside knowledge. Give concise reasons in the same order."""}


def api(path, body=None):
    data = json.dumps(body).encode() if body else None
    with urllib.request.urlopen(endpoint+path,data,timeout=300) as res:
        return json.load(res)


def judge():
    meta = next(m for m in api("tags")["models"] if m["name"]==model)
    out = dict(provider="Ollama", endpoint=endpoint+"chat", version=api("version"),model=meta,
               raw_run_sha256=digest,embedding_version="N/A direct rubric",options=options,
               think=False,stream=False,prompts=instructions,cases={})
    for row in rows:
        a,e = row["agent"],row["expected"]
        q = row["question_id"]
        results = out["cases"][q] = {}
        for task,prompt in instructions.items():
            data = dict(question=e["question"],groups=[z["excerpts"] for z in row["generation_context"]])
            if task=="answer":
                data.update(answer=a["answer"],claims=[c["text"] for c in a["claims"]])
                sizes = dict(faithfulness=len(a["claims"]),relevancy=1)
            elif e["expected_claims"]:
                data.update(requirements=[c["text"] for c in e["expected_claims"]])
                sizes = dict(useful=len(data["groups"]),covered=len(data["requirements"]))
            else:
                results[task] = dict(skip="no required claims")
                continue
            props = {k:dict(type="array",minItems=n,maxItems=n,items=dict(type="integer",
                     enum=[0,1,2] if task=="answer" else [0,1])) for k,n in sizes.items()}
            props["reasons"] = dict(type="array",items=dict(type="string"))
            schema = dict(type="object",properties=props,required=list(props))
            messages = [dict(role="system",content=prompt),dict(role="user",content=json.dumps(data,ensure_ascii=False))]
            item = results[task] = dict(prompt_sha256=sha(json.dumps(messages,ensure_ascii=False).encode()),schema=schema)
            try:
                response = api("chat",dict(model=model,messages=messages,format=schema,options=options,think=False,stream=False))
                item["response"] = response
                v = json.loads(response["message"]["content"])
                if response["done_reason"]!="stop" or any(len(v[k])!=n or any(type(b)!=int or b not in props[k]["items"]["enum"] for b in v[k]) for k,n in sizes.items()):
                    raise ValueError("invalid output")
                item["labels"] = v
            except Exception as exc:
                item["failed"] = str(exc)
            print(q,task,item.get("failed","ok"),flush=True)
    save(base/"judge.json",out)


if __name__=="__main__" and sys.argv[1]=="judge":
    judge()

