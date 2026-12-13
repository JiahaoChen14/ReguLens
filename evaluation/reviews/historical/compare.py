"""Evaluate complete signed packets only. No imputation or substitution."""
from statistics import mean, correlation
import json
from pilot import base, digest, rows

judge = json.loads((base/"judge.json").read_bytes())
assert judge["raw_run_sha256"] == digest
metrics = ["faithfulness","answer_relevancy","context_precision","context_recall","claim_faithfulness"]
support = {"Supported":1,"Partially Supported":.5,"Unsupported":0,"Unverifiable":None}
relevance = {"Fully Relevant":1,"Partially Relevant":.5,"Irrelevant":0}


def avg(v):
    return mean(v) if v and None not in v else None


def stats(pairs):
    if not pairs:
        return dict(n=0, MAE=None, mean_signed_bias=None, spearman=None)
    a,b = zip(*pairs)
    return dict(n=len(a), MAE=mean(abs(x-y) for x,y in pairs),
                mean_signed_bias=mean(x-y for x,y in pairs),
                spearman=correlation(a,b,method="ranked") if min(len(set(a)),len(set(b)))>1 else None)


def compare():
    forms = {}
    for r in rows:
        q = r["question_id"]
        doc = json.loads((base/(q+".json")).read_bytes())
        assert (doc["question_id"],doc["raw_run_sha256"],doc["case_sha256"]) == (q,digest,r["case_sha256"])
        assert doc["legacy_projection"]==r["generation_context"]
        assert all(doc[k]==r["agent"][k] for k in ("answer","claims","citations"))
        h = doc["human"]
        if h["reviewer"] and h["date"] and h["blind_confirmed"] is True:
            assert [c["claim"] for c in h["claims"]]==list(range(1,len(doc["claims"])+1))
            for c,orig in zip(h["claims"],doc["claims"]):
                assert c["legal"] and c["joint_support"] and c["faithfulness"] in support
                assert [z["citation"] for z in c["pairs"]]==list(range(1,len(orig["citations"])+1))
                assert all(z["support"] and z["reason"] for z in c["pairs"])
            assert [x["claim_id"] for x in h["required"]]==[x["claim_id"] for x in r["expected"]["expected_claims"]]
            assert all(x["completeness"] for x in h["required"]) and h["refusal"]["reason"]
            assert h["relevancy"] in relevance
            if h["required"]:
                assert len(h["context_useful"])==len(doc["legacy_projection"])
                assert len(h["required_in_context"])==len(h["required"])
                assert all(i in (0,1) for i in h["context_useful"]+h["required_in_context"])
            forms[q]=h
    ready = len(forms)==len(rows)
    results = []
    for r in rows:
        q = r["question_id"]
        item = judge["cases"][q]
        ans = item["answer"].get("labels",{})
        ctx = item["context"].get("labels",{})
        f = [v/2 for v in ans.get("faithfulness",[])]
        j = [avg(f),avg([v/2 for v in ans.get("relevancy",[])]),avg(ctx.get("useful")),avg(ctx.get("covered"))]
        n = len(r["agent"]["claims"])
        other = [None]*(4+n)
        if ready:
            h = forms[q]
            hf = [support[c["faithfulness"]] for c in h["claims"]]
            other = [avg(hf),relevance[h["relevancy"]],avg(h["context_useful"]) if h["required"] else None,
                     avg(h["required_in_context"]),*hf]
        for i,(x,y) in enumerate(zip(j+(f or [None]*n),other)):
            status = item["answer" if i not in (2,3) else "context"]
            results.append(dict(question=q,metric=metrics[min(i,4)],claim=i-3 if i>=4 else None,
                judge=x,human=y,difference=x-y if None not in (x,y) else None,
                judge_missing=status.get("skip") or status.get("failed")))
    paired = {m:[(v["judge"],v["human"]) for v in results if v["metric"]==m and v["difference"] is not None] for m in metrics}
    binary = paired["claim_faithfulness"]
    return dict(raw_run_sha256=digest,signed=len(forms),ready=ready,results=results,
        statistics={m:stats(p) for m,p in paired.items()},
        confusion_human_rows_judge_columns_0_1=[[sum((x==1)==j and (y==1)==h for x,y in binary)
            for j in (False,True)] for h in (False,True)] if binary else None,
        disagreements=[v for v in results if v["difference"]] if ready else None)


if __name__=="__main__":
    print(json.dumps(compare(),indent=2,ensure_ascii=True))
