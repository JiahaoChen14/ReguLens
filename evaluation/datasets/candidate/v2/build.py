"""From repository root, run with Python 3.11. Offline only."""

from pathlib import Path
import json, re, hashlib, collections

ext = Path("data/evaluation/external")
orig = ext / "eu_ai_act_qa_original"
files = [orig / f"qa_{f}.jsonl" for f in ("set", "amended", "extended")]


def rows(p):
    return list(map(json.loads, p.read_text(encoding="utf8").splitlines()))


data = {r["id"]: dict(r, file=f.name) for f in files for r in rows(f)}
v = Path("evaluation/datasets/agent_quality_v1.jsonl")
b = ext / "eu_ai_act_qa_bilingual/questions.json"
g = rows(v)
q = json.loads(b.read_bytes())

import xml.etree.ElementTree as ET

raw = Path("data/raw/en")
oj = sorted((raw / "original").glob("*.0*.fmx.xml"))
cl = next((raw / "formex").glob("*0001.xml"))


def clean(e):
    return " ".join(" ".join(e.itertext()).split()).replace("10 25 .", "10^25 .")


def law(f):
    xml = f.read_text("utf8")
    if f == cl:
        xml, n = re.subn(
            r'<\?CLG.MDFO ID="[^"]+" IDREF="([^"]+)" ACTION="DELETED".*?<\?CLG.MDFC ID="\1".*?\?>',
            "",
            xml,
            flags=re.S,
        )
        assert n == 4
    root = ET.fromstring(xml)
    d = {}
    for a in root.iter("ARTICLE"):
        k = a.findtext("TI.ART").split()[-1]
        d[k] = clean(a)
        for p in a.findall("PARAG"):
            d[k + "." + p.findtext("NO.PARAG").strip(". ")] = clean(p)
        if k in ("3", "5", "99", "113", "2", "6", "53", "55", "27", "26"):
            for p in a.findall("PARAG") or [a]:
                pre = k + "." + p.findtext("NO.PARAG", "").strip(". ") if p != a else k
                for i in p.findall("./ALINEA/LIST/ITEM/NP"):
                    d[pre + "." + i.findtext("NO.P").strip("(). ")] = clean(i)
    annex = (
        ET.parse(oj[3]).find(".//CONTENTS")
        if f == oj[0]
        else list(root.iter("CONS.ANNEX"))[2].find("CONTENTS")
    )
    d["III"] = clean(annex)
    return d


old, now = law(oj[0]), law(cl)

import sys

D = Path("evaluation/datasets/candidate/v2")


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def dump(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, allow_nan=False)


outputs = {}


def save(name, x):
    outputs[name] = (
        x if isinstance(x, str) else "".join(dump(t) + "\n" for t in x)
    ).encode()


def read(name):
    lines = [s.split("|") for s in (D / name).read_text("utf8").splitlines()]
    d = {k: v for k, *v in lines}
    assert len(lines) == len(d) and d.keys() <= data.keys()
    return d


review = read("review.psv")
rev = read("revisions.psv")
prov = orig / "provenance.json"
meta = json.loads(prov.read_bytes())
snapshot = json.loads(Path("data/processed/current.json").read_bytes())["snapshot"]
chunks = Path("data/processed/snapshots") / snapshot / "chunks.jsonl"
cs = rows(chunks)
assert snapshot == "4d1dcc6a4601f5403d203578ae3ea6d4d1926620a7d8746d2e9f6374cd7c6afb"
assert not now.get("10.5") and old["10.5"]
assert all(digest(f) == meta["files"][f.name]["sha256"] for f in files)


def norm(value):
    return re.sub("[^a-z0-9]", "", value.lower())


for row in data.values():
    for quote in row.get("evidence", []):
        assert norm(quote) and any(
            norm(quote) in norm(now[u.split("_")[1]]) for u in row["gold_units"]
        ), row["id"]
assert len(review) == len(data) == len(q) == 123 and len(g) == 46
assert digest(v) == "8ad61500cac70bef9ad81ce311d4a2b8906edf350623a1e46822a10d31ef8b59"
assert all(
    y["query_en"] == data[y["question_id"]]["question"]
    and y["reference"] == data[y["question_id"]]["reference"]
    for y in q
)
excluded = [
    {k: r[k] for k in ("chunk_id", "structure_path", "source_xml_locator", "text")}
    for r in cs
    if r["retrievable"]
    and re.search(
        r"/article:10/paragraph:5/|/annex:I/annex_section:a/point:1$|/annex:VIII/annex_section:b/point:[79]$",
        r["structure_path"],
    )
]
assert len(excluded) == 10
save("deleted.jsonl", excluded)
by = collections.defaultdict(list)
mapped = {r["question_id"]: r for r in q}
assert mapped.keys() == data.keys()
chunks_by_id = {r["chunk_id"]: r for r in cs}
for y in g:
    by[y["upstream_question_id"]].append(y)
    assert y["question"] == mapped[y["upstream_question_id"]]["query_" + y["query_language"]]
    for source in y["source_evidence"]:
        chunk = chunks_by_id[source["chunk_id"]]
        assert source["official_excerpt"] and source["official_excerpt"] in chunk["text"]
        assert source["source_xml_locator"] == chunk["source_xml_locator"]
    assert y["CELEX"] == "02024R1689-20260727" and re.search(
        "[一-龥]", y["reference_answer"]
    )
    assert set(y["expected_chunk_ids"]).isdisjoint(e["chunk_id"] for e in excluded)
draft = v.with_name("agent_quality_v1.0.0-draft.3.jsonl")


def locked(p):
    return [
        x for x in p.read_bytes().splitlines(True) if json.loads(x)["split"] == "test"
    ]


assert locked(v) == locked(draft) and len(locked(v)) == 25
assert len(by) == 30 and all(len({r["split"] for r in rr}) == 1 for rr in by.values())
assert all("2026 年 12 月 2 日" in r["reference_answer"] for r in by["s15"])
labels = dict(
    C="Current Version Compatible",
    I="Incomplete",
    S="Superseded",
    O="Out of Scope",
    A="Ambiguous",
    R="Requires Further Investigation",
    U="Compatible With Updated Answer",
)
terms = {
    "provider": "提供者",
    "deployer": "部署者",
    "market surveillance authorit": "市场监督机构",
    "general-purpose AI model": "通用人工智能模型",
    "notified bod": "公告机构",
    "high-risk AI system": "高风险 AI 系统",
    "authorised representative": "授权代表",
    "SMC": "小型中等市值企业",
}


def check(en, zh):
    errors = []
    en = re.sub(
        r"(?<=\d) (?=\d{3}\b)", "", en.replace("third paragraph", "3 paragraph")
    )
    for m, n in [("February", 2), ("July", 7), ("August", 8), ("December", 12)]:
        en = re.sub(r"(\d+) " + m + r" (\d{4})", lambda a: f"{a[2]}年{n}月{a[1]}日", en)
    for field, pattern in [
        ("digits", r"\d+"),
        ("dates", r"\d+年\d+月\d+日"),
        ("percent", r"\d+%"),
        ("points", r"\([a-z\d]+\)"),
        ("exponents", r"10\^\d+"),
    ]:
        if sorted(re.findall(pattern, en.replace(" %", "%"))) != sorted(
            re.findall(pattern, zh)
        ):
            errors.append(field)
    for a in re.findall(r"Articles? (\d+[a-z]?)", en):
        if not re.search("第" + a + r"(?![a-z\d])", zh):
            errors.append("article " + a)
    for a in re.findall(r"Annex ([IVX]+)\b", en):
        if "附件" + a not in zh:
            errors.append("annex " + a)
    for a, z in terms.items():
        if a.lower() in en.lower() and z not in zh:
            errors.append(a)
    return errors


audit = []
candidate = []
tracks = []
history = []
checks = []
table = []
evidence = {}
queue = []
for i, r in data.items():
    refs, code, note, zq, za = review[i]
    keys = refs.split()
    for k in keys:
        a, both = old.get(k), now.get(k)
        assert both or k == "10.5", k
        evidence[k] = dict(
            locator=k,
            original_2024=a,
            current_2026=both,
            delta=(
                "added"
                if not a
                else "deleted" if not both else "same" if a == both else "changed"
            ),
        )
    rr = by.get(i, [])
    legacy = [
        {
            k: y[k]
            for k in (
                "question_id",
                "split",
                "question",
                "reference_answer",
                "expected_article_refs",
                "answerable",
            )
        }
        for y in rr
    ]
    split = (
        rr[0]["split"]
        if rr
        else (
            "dev"
            if i
            in "a05 a06 a07 a08 a09 a10 x03 x58 x65 x67 x68 x69 x78 x44 x46 x47 x50 x52 x53 x54 s03 s04 s11 s13 s16 s20 u01 u05 u07 u08 u12 m03 m13 x48 x51 x77 x79 x80".split()
            else "test"
        )
    )
    suite = (
        "Amendment"
        if i.startswith("a") or r.get("new_in_2026") or i in ("s15", "m12")
        else (
            "Historical"
            if code == "S"
            else (
                "Unanswerable"
                if code == "O"
                else "Diagnostic" if code != "C" else "Core"
            )
        )
    )
    date = "2024-07-12" if r["file"] == "qa_set.jsonl" else "2026-07-27"
    errors = {"question": check(r["question"], zq), "answer": check(r["reference"], za)}
    if i in rev:
        errors["revision"] = check(*rev[i])
    checks.append(dict(id=i, errors=errors, second_pass="same_session_self_review"))
    if any(errors.values()):
        print(i, errors)
    status = "Needs Expert Review" if code in "AR" else "Source-Checked"
    audit.append(
        dict(
            upstream=r,
            dataset_revision=meta["revision"],
            question_version=date,
            answer_version=date,
            selected=bool(rr),
            legacy=legacy,
            question_type=rr[0]["question_type"] if rr else r.get("topic", r["type"]),
            hop_type=r["type"],
            original_evidence_quote=r.get("evidence"),
            decision=labels[code],
            source_keys=keys,
            version_delta={k: evidence[k]["delta"] for k in keys},
            impact_and_recommendation=note,
            confidence="medium" if code in "AR" else "high",
            unresolved=note if code in "AR" else None,
            review_status=status,
        )
    )
    base = dict(
        group_id=i,
        version="2.0.0-candidate.1",
        split=split,
        suite=suite,
        question_en=r["question"],
        question_zh=zq,
        reference_answer_en=r["reference"],
        reference_answer_zh=za,
        legal_source_language="en",
        legal_version="2024-07-12" if code == "S" else "2026-07-27",
        translation_model="OpenAI Codex GPT-6 (session, build unknown)",
        translation_prompt_version="12.3-faithful-1",
        translation_timestamp="2026-12-12T10:55:15+08:00",
        translation_status=(
            "Needs Review" if any(errors.values()) else "AI Self-Reviewed"
        ),
        source_keys=keys,
        decision=labels[code],
        proposed_revision=(
            dict(
                reference_answer_en=rev[i][0],
                reference_answer_zh=rev[i][1],
                status="AI Proposed Revision",
                legal_version="2026-07-27",
            )
            if i in rev
            else None
        ),
        formal=False,
    )
    candidate.append(base)
    if i in ("m04", "m12", "s15"):
        history.append(
            dict(
                group_id=i,
                split=split,
                legal_version="2024-07-12",
                reference="upstream",
                status="Historical Only",
            )
        )
    for lang in ("zh", "en"):
        tracks.append(
            dict(
                group_id=i,
                question_id=i + "-" + lang,
                split=split,
                query_language=lang,
                expected_answer_language="zh",
                actual_answer_language=None,
                track="ZH" if lang == "zh" else "EN-to-ZH",
                existing=i + "-" + lang in [y["question_id"] for y in rr],
            )
        )
    queue.append(
        dict(
            group_id=i,
            state="blocked_no_frozen_observation",
            source_keys=keys,
            split=split,
            required_review=note,
            task_sha256=None,
        )
    )
    table.append(
        "| "
        + " | ".join(
            (
                i,
                ",".join(y["question_id"] for y in rr) or "—",
                split,
                code,
                suite,
                refs,
                note,
            )
        )
        + " |"
    )
save("audit.jsonl", audit)
save("candidate.jsonl", candidate)
save("tracks.jsonl", tracks)
save("history.jsonl", history)
save("checks.jsonl", checks)
save("review_queue.jsonl", queue)
save("evidence.jsonl", [evidence[k] for k in sorted(evidence)])
save(
    "table.md",
    "|ID|旧记录|建议划分|结论|分组|法源|影响及处理|\n|---|---|---|---|---|---|---|\n"
    + "\n".join(sorted(table, key=lambda s: "—" in s))
    + "\n",
)
inputs = [
    *files,
    v,
    draft,
    b,
    prov,
    cl,
    oj[0],
    oj[3],
    chunks,
    D / "contract.py",
    D / "interfaces.json",
    D / "review.psv",
    D / "revisions.psv",
    Path(__file__).relative_to(Path.cwd()),
]
print(collections.Counter(y["decision"] for y in audit))
print(collections.Counter((y["suite"], y["split"]) for y in candidate))
print(collections.Counter((y["upstream"]["file"], y["selected"]) for y in audit))
assert len(tracks) == 246 and len({t["question_id"] for t in tracks}) == 246
assert all(
    t["split"] == y["split"]
    for t in tracks
    for y in g
    if t["group_id"] == y["question_group_id"]
)
assert sum(t["existing"] for t in tracks) == 46
assert collections.Counter(data[x["upstream_question_id"]]["file"] for x in g) == {
    "qa_set.jsonl": 37, "qa_extended.jsonl": 9
}
assert collections.Counter(r["suite"] for r in candidate) == {
    "Core": 40, "Historical": 1, "Amendment": 26, "Diagnostic": 46, "Unanswerable": 10
}
assert not any(any(c["errors"].values()) for c in checks)
save(
    "manifest.json",
    dump(
        dict(
            inputs={p.as_posix(): digest(p) for p in inputs},
            outputs={k: hashlib.sha256(x).hexdigest() for k, x in outputs.items()},
            snapshot=snapshot,
            revision=meta["revision"],
        )
    )
    + "\n",
)
if sys.argv[1:] == ["--build"] and (D / "manifest.json").exists():
    print("Rebuilding draft in candidate/v2 only")
for name, content in outputs.items():
    p = D / name
    if sys.argv[1:] == ["--build"]:
        p.write_bytes(content)
    else:
        assert p.read_bytes() == content, name
