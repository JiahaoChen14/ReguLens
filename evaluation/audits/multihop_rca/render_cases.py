"""Render the bilingual case table from the audit join."""
import json
from pathlib import Path

HERE = Path(__file__).parent
CASES = {
    "m01": ["两路命中，两目标都执行。"] * 2,
    "m03": ["阈值组在池但两种排序均超预算。D 合为一问，只有豁免组。指数已展平。"] * 2,
    "m05": ["RRF 挤出附件，CE 恢复。D 的 Article Cap 保护附件。",
            "Dense 的附件被融合挤出，CE 未恢复。D 合成一问，只交付第 5 条。"],
    "m06": ["高风险总则和罚款在原题和 D 的池中均缺失。依赖解锁，罚款目标被误判已覆盖。",
            "类别与总则在原题池外，罚款进池后超预算。D 只交付附件，并在合并截断时丢失。"],
    "m11": ["原题 R4 完整。D 披露目标被评为 Unanswerable，罚款目标等待前置而未执行。",
            "原题罚款在池外。D 两目标执行，罚款从 RRF 1 掉到 CE 14，去掉原题后到 1。"],
    "m12": ["D 找到日期和罚款，三片组成的禁令组在候选阶段缺片。"] * 2,
    "m13": ["范围与文档目标都执行，依赖解锁。两个文档组共用一个 Chunk。"] * 2,
    "a04": ["日期组池外。D 用一问检索，只交付禁止行为。"] * 2,
    "a11": ["适用日期组池外。两目标已执行，D 用技术文档证据覆盖日期目标。"] * 2,
    "x71": ["原题两组均在每路 20 之外，扩到 30 后 R4 完整。D 只交付禁止行为。",
            "原题缺禁止行为，D 反过来缺日期。固定图扩展能补原题的行为组。"],
    "x74": ["原题 R4 完整。D 计划出现 1:0^25，阈值未送达，期限查询等待前置而未执行。",
            "原题 R4 完整。D 两目标执行，子查询前 10 无 Gold，Coverage 均称已覆盖。"],
    "x76": ["原题附件 CE 由 2 降到 13。D 两目标并集完整，最终轮转截掉附件。",
            "附件入池但两种排序均超预算。D 两目标执行，附件未进子查询前 10。"],
    "x77": ["一个查询找齐两种豁免。"] * 2,
}

def append(lines, values):
    lines.append("| " + " | ".join(str(v).replace("|", "&#124;").replace("\n", " ") for v in values) + " |")

def main():
    tracks = json.loads((HERE / "diagnosis.json").read_text(encoding="utf-8"))["tracks"]
    lines = [
        "# ReguLens 第一轮多跳逐题诊断", "",
        "26 条语言轨均已核对 Gold 在活动 SQLite、JSONL、BM25 和隔离 Qdrant 副本中的成员资格。Dense 为补测全库精确排名与余弦，BM25 为完整正匹配排名与分数。RRF、CE 名次取历史每路 K=20，中文使用 B 词表。∅ 表示该阶段无候选。完整分数、每路前 10/20/30、Dense 前 50/100、Gold 英文正文、词项和执行参数见 [逐题证据](diagnosis.json)。",
        "", "## 原题与证据轨迹", "",
        "| 题 / 语言 | 原题 | Gold 引用组 | Dense 名次/余弦 | BM25 名次/分数 | RRF | CE | R1/R2/R3/R4 满召回 @10 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for t in tracks:
        replay = next(x["modes"] for x in t["original_runs"] if x["width"] == 20 and
                      x["input"] in ("original_en", "expanded_zh"))
        lex = next(x for x in t["bm25_full"] if x["input"] in ("original_en", "expanded_zh"))
        groups, dense, sparse, rrf, ce = [], [], [], [], []
        for g, ids in t["gold_groups"].items():
            groups.append(g + (" [" + ", ".join(x[:8] for x in ids) + "]" if len(ids) > 1 else ""))
            exact = [t["exact_dense_gold"][cid] for cid in ids]
            dense.append(", ".join(f"{hit['rank']}/{hit['cosine']:.4f}" for hit in exact))
            sb = [lex["gold"][cid]["rank_score"] for cid in ids]
            sparse.append(", ".join(f"{x[0]}/{x[1]:.2f}" if x else "∅" for x in sb))
            for out, tag in ((rrf, "hybrid"), (ce, "hybrid_rerank")):
                out.append(", ".join(str(replay[tag]["gold"].get(cid, {}).get("rank", "∅")) for cid in ids))
        append(lines, [f"{t['id']}/{t['language']}", t["question"],
                       *(" · ".join(a) for a in (groups, dense, sparse, rrf, ce)),
                       "/".join(str(int(replay[m]["final"]["full"])) for m in ("dense", "bm25", "hybrid", "hybrid_rerank"))])
    lines.extend([
        "", "## 目标执行、合并与根因", "",
        "D 计划及执行来自历史运行，子查询 Gold 排名来自第一轮 D 回放。r 表示调用轮次。D 三个值依次为并集 / 无 Cap / 生产规则，按完整组数表示。人工列是两个语言轨共享的同一套英文查询，显示子查询并集 / 固定预算合并完整组数。A–E 列为历史最终满召回。",
        "", "| 题 / 语言 | D 依赖与执行 | D 每次调用 @10 完整组 | D 完整组数 | 人工完整组数 | A/B/C/D/E | 根因及逐题证据 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ])
    for t in tracks:
        d = t["historical_agents"]["D"]
        plans = []
        for q in d["plans"]:
            qid = q["subquery_id"]
            rounds = ",".join(str(x["round"]) for x in d["history_retrieved_gold"] if x["id"] == qid)
            plans.append(qid + ("←" + ",".join(q["dependencies"]) if q["dependencies"] else "") +
                         (f" r{rounds}" if rounds else " 未执行"))
        calls = [f'{x["id"]}/r{x["round"]} ' + (", ".join(g for g, v in x["top10_gold"].items() if v["complete"]) or "∅")
                 for x in t["replay_d"]["calls"]]
        merge = t["replay_d"]["merges"]
        n = len(t["gold_groups"])
        append(lines, [f"{t['id']}/{t['language']}", " · ".join(plans), " · ".join(calls),
                       " · ".join(f'{len(merge[k]["complete_groups"])}/{n}' for k in ("union", "uncapped", "production")),
                       " · ".join(f'{len(t[k]["complete_groups"])}/{n}' for k in ("focused_english_union", "focused_english_merge")),
                       "/".join(str(int(t["historical_agents"][s]["final"]["full"])) for s in "ABCDE"),
                       CASES[t["id"]][t["language"] == "zh"]])
    (HERE / "cases.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

if __name__ == "__main__":
    main()
