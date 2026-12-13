# ReguLens Stage 02 英文知识库报告

核验日期为 2026-12-09。统计来自活动 SQLite，逐行核对同快照的 JSONL，并用本地 EUR-Lex/CELLAR 官方 Formex XML 核对原文和结构。

## 法规版本与来源

| 用途 | CELEX | 版本 | 官方英文来源 |
| --- | --- | --- | --- |
| 主法规语料 | `02024R1689-20260727` | 2026-07-27 整合版，英文 `001.001`，Formex `PROD.SEQ=001.001.0` | [EUR-Lex](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727) · [CELLAR FMX4](https://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip) |
| 独立 Recital 补充资料 | `32024R1689` | 2024-07-12 原始公布版，`OJ-2024-07-12` | [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2024/1689/oj/eng) · [CELLAR FMX4](https://publications.europa.eu/resource/cellar/dc8116a1-3fe6-11ef-865a-01aa75ed71a1.0006.02/zip) |

主法规 XML 为 `data/raw/en/formex/CL2024R1689EN0010010.0001.xml`，Recital 源 XML 为 `data/raw/en/original/L_202401689EN.000101.fmx.xml`。构建核对了 manifest 中两份英文来源的 21 个文件的 SHA-256。原始版补充资料含 180 个 Recital 节点和 52 个附属注释节点。Recital 编号在 XML 中完整覆盖 1–180。原始版条款和附件可从官方源文件和历史快照查阅。

## 结构与检索规模

| 活动语料 | Article | Paragraph | Point | Subpoint | Definition | Annex | Recital | Legal Node | 可检索 Chunk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026 英文整合版 | 119 | 562 | 537 | 127 | 70 | 14 | 0 | 2,514 | 955 |
| 2024 英文 Recitals | 0 | 0 | 0 | 0 | 0 | 0 | 180 | 232 | 180 |
| 合计 | 119 | 562 | 537 | 127 | 70 | 14 | 180 | 2,746 | 1,135 |

结构数按 `legal_nodes.node_type` 统计。Paragraph 和 Point 分别包含修法引文内的 9 个和 1 个节点。Legal Node 总数还包括文本、标题、注释和表格等结构。SQLite 和 JSONL 各有 1,210 条 Chunk 记录，其中 75 条为 `retrievable=false` 的拆分容器。

## Chunk 长度

对 `retrievable=true` 的 `text` 按 Unicode 码点统计。P90 和 P95 使用最近秩。

| 活动语料 | 最短 | 中位数 | 平均 | P90 | P95 | 最长 | ≤1,800 | 1,801–3,200 | >3,200 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026 英文整合版 | 5 | 309 | 400.80 | 820 | 1,071 | 1,749 | 955 | 0 | 0 |
| 2024 英文 Recitals | 145 | 1,053 | 1,332.96 | 2,772 | 3,275 | 4,905 | 141 | 28 | 11 |
| 合计 | 5 | 357 | 548.63 | 1,169 | 1,603 | 4,905 | 1,096 | 28 | 11 |

## 法律引用

按引用的来源节点归属统计。一个组合引用可以产生多个目标记录。

| 来源 | 类型 | Resolved | Ambiguous | Unresolved | 合计 |
| --- | --- | ---: | ---: | ---: | ---: |
| 2026 英文整合版 | 内部 | 1,071 | 11 | 101 | 1,183 |
| 2026 英文整合版 | 外部 | 0 | 0 | 365 | 365 |
| 2024 英文 Recitals | 内部 | 0 | 0 | 43 | 43 |
| 2024 英文 Recitals | 外部 | 0 | 0 | 244 | 244 |
| 合计 | | 1,071 | 11 | 753 | 1,835 |

活动快照中 1,835 条引用的起止偏移均能从所属节点片段取回记录的原文。抽查整合版 Article 6 指向 Annex III、Article 50 指向 Article 56(6) 与 Article 98(2)，解析目标与引文相符。引用状态记录的是规则匹配结果，整批引用的语义准确率和召回率仍待人工标注。

## 已知问题核查

| 检查项 | 实际结果 |
| --- | --- |
| Article 3 | 原来的 71 条由 68 个 `definition`、1 条定义导语和 2 个误分类为 `point` 的定义组成。14a、14b 现归类为 Definition。整条查询仍返回 71 条，其中 70 个定义、1 条导语。按 `point="14a"` 查询可返回对应定义。 |
| 长 Recital | 9、10、29、33、49、53、58、139、141、143、158 共 11 条超过 3,200 字符。各自的 Chunk 与单个 XML `CONSID` 的原始和显示文本一致。最长是 Recital 158，共 4,905 字符，保留完整内容。 |
| Annex II | XML 中 16 个无编号 `ITEM` 均有独立来源定位，文本片段各进入可检索语料一次。核对了列表文本和边界，未发现缺项或明显合并。 |
| Annex XIV | XML 中 6 张表全部保存为独立可检索表格 Chunk，共 28 行和 56 个单元格。表格按原顺序保留，Chunk 可在表格正文之前附带小节标题。 |
| Article 1 特殊字符 | 2024 年原始版 `STI.ART` 为 `Subject matter` 加 U+0060，整合版末尾为 U+0027。两个 XML 中的字符均真实存在。整合版节点原样保留其标题，原始版标题仍保留在官方源文件中。 |
| 引用误解析 | 修复组合引用误把介词 `of` 当成附加编号的问题。识别 Article 3 的 14a、14b 经 Annex 引用 Recommendation 的外部作用域，目标分别为 `32003H0361`、`32025H1099`，均保留 `unresolved`。 |
| 文本完整性与重复 | 2,746 个 Legal Node 的 `raw_text` 与 XML 定位逐一相符。可检索 Chunk 未发现重复 ID 或同版本重复结构路径。6 组内容完全相同的文本对应不同法条或附件位置，保留各自的定位。 |

### 待后续处理

- 整合版仍有 101 条内部引用未解析和 11 条歧义。已确认规则会把某些组合定位拆开。例如 `Chapter III, Section 2` 的后一段会在多个 Chapter 的 Section 2 之间产生歧义。跨片段、连续省略、区间和带限定语的组合引用需进一步验证。
- 原始版 Recitals 的 43 条内部引用保留原始版本作用域。活动快照只收录该版本的导言理由，条款目标未入库，未将它们自动绑定到后来的整合版。
- 609 条外部引用保留未解析状态。当前范围内不引入外部法规。

## 存储一致性与自动化测试

- 逐行比较 SQLite `data_json` 和同快照 JSONL，包括 2,746 条 Legal Node、1,210 条 Chunk、1,835 条法律引用和 11 条解析告警。各表记录和顺序一致。
- SQLite `integrity_check` 返回 `ok`，`foreign_key_check` 无结果。原有快照发布验证通过。
- `G:\AI\envs\regulens\python.exe -m unittest discover -s tests -v` 共 19 项，全部通过。覆盖 Article 3 分类与查询、引用偏移与外部作用域、同源文本、Chunk 覆盖、稳定重建和发布失败时的指针保护。
- `G:\AI\envs\regulens\python.exe scripts/validate_stage01.py` 通过，包含英文官方 Formex 校验和环境检查。

## Stage 03 读取约定

从项目根目录将 `src` 加入 `PYTHONPATH`。入口为 `data/processed/current.json` 指向的快照。当前验证的 SQLite 路径为 `data/processed/snapshots/4d1dcc6a4601f5403d203578ae3ea6d4d1926620a7d8746d2e9f6374cd7c6afb/knowledge.sqlite3`，JSONL 位于同一目录。批量读取时先固定快照路径。

```python
from regulens.knowledge import (
    db_path, query, get_article, get_paragraph, get_node, get_chunk,
    get_parent, get_children, get_references,
)

db = db_path()
article_3_chunks = query(db, language="en", article=3)
annex_iii_chunks = query(db, language="en", annex="III")
recitals = query(db, language="en", celex="32024R1689")
article_6, = get_article(db, 6, "en")
paragraph, = get_paragraph(db, 6, 2, "en")
children = get_children(db, paragraph["node_id"])
outgoing = get_references(db, paragraph["node_id"])
incoming = get_references(db, article_6["node_id"], incoming=True)
```

`query()` 默认返回整合版的可检索 Chunk，`all_versions=True` 可同时读取整合版和 Recitals。节点的 `source_file`、`source_xml_locator` 和 `raw_file_hash` 可供引文核对。`get_references()` 默认只查当前节点直接拥有的引用，可遍历子树汇总整条 Article。

> **Active** · 新评测遵循 [Evaluation Framework V2](../evaluations/README.md)。
