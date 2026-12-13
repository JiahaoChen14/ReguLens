> 历史记录。本文的德语、双语方案、测试结果及后续开发建议均属于当时的实现。当前约定见 [README](../../README.md)、[AGENTS.md](../../AGENTS.md) 和 [英文知识库报告](stage_02_english_only.md)。

> **Historical** · 新评测遵循 [Evaluation Framework V2](../evaluations/README.md)。

# ReguLens Stage 02.1 交接

2026-12-09 发布。Stage 03 可通过 `regulens.knowledge` 读取已验证快照。人工双语核验和引用规则的长尾案例继续保留在数据中。

## 来源与版本

| CELEX | 语言 | 版本 | 主法律 XML | 用途 |
| --- | --- | --- | ---: | --- |
| 02024R1689-20260727 | DE | 001.002.0 | 1 | 固定整合正文，含德语勘误 |
| 02024R1689-20260727 | EN | 001.001.0 | 1 | 固定整合正文 |
| 32024R1689 | DE | OJ-2024-07-12 | 14 | 原始公布正文、序言和 13 个附件 |
| 32024R1689 | EN | OJ-2024-07-12 | 14 | 原始公布正文、序言和 13 个附件 |

整合版的 `INFO.CONSLEG` 核对 `PROD.SEQ`、`START.DATE`，语言取自 `CONS.DOC/BIB.INSTANCE/LG.DOC`。整合生效起始标识为 2026-07-27。`PREAMBLE` 仅有空的 `PREAMBLE.INIT` 和 `PREAMBLE.FINAL`。整合版有 14 个 Annex，其中 Annex XIV 有 6 张表。

两份原始资料从 CELLAR 的 CELEX 入口以 `Accept: application/zip;mtype=fmx4` 和各自的 `Accept-Language` 下载，均为 HTTP 200。响应记录时间分别为 2026-12-09 07:46:37 和 07:46:41 UTC，取自下载响应的 HTTP Date。原始 FMX4 使用 `PUBLICATION` 和 `DOC` 描述文件校验官方公报编号、2024-07-12 刊行日期、ELI、语言和法律文件清单。Manifest 将原始资料保存在 `original_documents`，将整合资料保存在 `documents`，逐文件保留路径、SHA256、格式、来源与下载元数据。原始 ZIP、HTTP 头和 XML 位于 `data/raw/de/original/` 和 `data/raw/en/original/`。 [CELLAR 官方入口](https://publications.europa.eu/resource/celex/32024R1689) · [EUR-Lex EN](https://eur-lex.europa.eu/eli/reg/2024/1689/oj/eng) · [EUR-Lex DE](https://eur-lex.europa.eu/eli/reg/2024/1689/oj/deu)

## Formex 与文本保真

- 整合版 `CONS.ACT/CONS.DOC/ENACTING.TERMS` 和原始版 `ACT/ENACTING.TERMS` 均以下级 `DIVISION` 表达 Chapter 和 Section。`ARTICLE` 包含 `TI.ART`、`STI.ART`、`PARAG/NO.PARAG` 和 `ALINEA`。`LIST/ITEM/NP/NO.P/TXT` 提供原编号和正文，重复嵌套形成 Subpoint。
- Article 3 的直接阿拉伯数字列表解析为 68 个 Definition，内层子项保留在对应定义下。Article 编号支持后缀，例如 `4a`。引用中的 `Article 3(1)` 查找 Definition。
- `CONS.ANNEX` 和单独的 `ANNEX` 文件共享解析规则。`TITLE` 保留标题，`GR.SEQ` 按实际 XML 嵌套建树。`P/LIST/ITEM` 和直接 `NP` 提供不同附件的列表结构。`TBL/CORPUS/ROW/CELL` 保留行列、字段属性、空单元格和表头。
- 原始版 `PREAMBLE/PREAMBLE.INIT`、`GR.VISA/VISA`、`GR.CONSID/GR.CONSID.INIT`、`GR.CONSID/CONSID`、`PREAMBLE.FINAL` 分别表达机构引言、法律依据、Whereas 引导语、Recital 和颁布公式。编号在 `CONSID/NP/NO.P`，从 1 到 180。
- `raw_text` 保留解析后的 XML 字符流，含 text 和 tail。`rendered_text` 给编号、列表和字段插入显示边界，按 `QUOT.START` 和 `QUOT.END` 的十六进制 `CODE` 还原引号，表格通过制表符保留列。`text_segments` 把每个字符运行分配给最近的结构节点，保留原始序列和定位。父级的整段视图可包含子级原文。
- 把书目和整合沿革归到 `metadata`。未知节点保留原标签、属性、文本和位置，写入 `parse_issues`。本次输入未发现未知标签。脚注和引用的修法文本分别保留为 `note`、`quotation`，有完整路径。
- 42 项 Manifest 文件均校验 SHA256。30 份法律 XML 共 15,778 个 text/tail 运行、2,045,293 个字符，构建逐运行核对每项有且仅有一个归属。测试对全部 9,926 个节点回查 XML 定位并逐字符比对。其余输入为压缩包、HTTP 头和书目描述 XML。

## Schema 与数据库

所有导出数据均按固定输入和树遍历顺序生成。表的常用检索字段独立成列，`data_json` 保存完整记录。下表列出字段组。

| 数据集 | 字段 |
| --- | --- |
| `documents` | `document_id`、`celex`、`language`、`document_version`、`document_kind`，及全量 Manifest 元数据，包括 `language_version` 和源文件列表 |
| `legal_nodes` | `node_id`、`document_id`、`celex`、`language`、`document_version`、`node_type`、`original_tag`、`number`、`number_key`、`title`、`parent_node_id`、`sibling_order`、`structure_path`、`raw_text`、`rendered_text`、`text_segments`、`source_file`、`source_url`、`source_xml_locator`、`raw_file_hash`、`source_order`、`xml_attributes`，及地址字段 |
| `text_segments` | `segment_id`、`type`、`number`、`raw_text`、`text`、`source_order`、`xml_locations` |
| `chunks` | `chunk_id`、`chunk_schema_version`、`document_id`、`celex`、`language`、`document_version`、`source_node_id`、`parent_chunk_id`、`structure_path`、`chunk_index`、`chunk_count`、`split_reason`、`split_strategy`、`retrievable`、`unit_type`、`title`、`text`、`raw_text`、`source_segment_ids`、`included_context_segment_ids`、`context`、`source_file`、`source_url`、`source_xml_locator`、`raw_file_hash`，及地址字段 |
| `bilingual_mapping` | `mapping_id`、`celex`、`structure_path`、`de_node_id`、`en_node_id`、`de_version`、`en_version`、`status`、`reason` |
| `legal_references` | `reference_id`、`source_node_id`、`source_chunk_id`、`source_segment_id`、`target_document_id`、`target_celex`、`target_node_id`、`target_structure_path`、`candidate_node_ids`、`target_kind`、`target_labels`、`reference_text`、`reference_type`、`resolution_status`、`start_char`、`end_char` |
| `parse_issues` | `issue_id`、`document_id`、`node_id`、`kind`、`source_file`、`locator`、`detail`，超长时含 `chunk_id` |
| `build_runs` | `build_id`、`built_at_utc`、`chunk_schema_version`、`input_hashes`、`manifest_sha256`、`statistics`、`validation` |

地址字段为 `chapter`、`section`、`article`、`paragraph`、`point`、`subpoint`、`annex`、`definition`、`recital`。引用偏移按 Python 字符切片 `segment["raw_text"][start_char:end_char]` 还原。`chunk_nodes` 辅助表以归属节点支持 Point 筛选，即使它保留在 Paragraph 的 Chunk 中。SQLite 提供 CELEX、语言、版本、地址、层级和引用目标索引。外键与 JSONL/SQLite 逐行一致性在发布前校验。

应用读取 `data/processed/current.json` 指向的 `snapshots/<build_id>/`。临时目录中先生成并验证全量 JSONL 和 SQLite，封存快照后通过单次 `os.replace` 切换指针。失败时当前指针和旧快照继续可用。根目录中旧的同名原型文件保留供回溯，Stage 03 通过 `db_path()` 或 `active_snapshot()` 读取本阶段产物。快照含四类主 JSONL、`parse_issues.jsonl`、`knowledge.sqlite3` 和包含全量统计的 `build_report.json`。

## Chunk、对齐与引用

Paragraph 默认整个保留。Article 无编号 Paragraph 时优先按 ALINEA。每个 Definition 和 Recital 独立成块。Annex 递归按标题下的子节、编号项、正文和表格生成，标题随正文或提供祖先上下文。超长 Paragraph 优先拆能独立引用的子结构，也可拆到 Formex 明确的段落边界。Chunk 保留 `context` 供展示祖先编号、标题和可用的前导文本。`retrievable=false` 的父 Chunk 表示结构分组，`chunk_index` 从 0 开始。每个选入检索范围的有效片段恰好覆盖一次。书目、制订说明、部分章标题和收尾等文本可经 Legal Node 访问。

长度用 Unicode code point 计数。整合 DE/EN 候选的 P95 分别为 1,741 和 1,713 字符，原始候选含独立的 Recital，P95 分别为 2,583 和 2,291 字符。配置软阈值 1,800，硬阈值 3,200。字符数无法直接推导模型 token 开销。节点 ID 使用文档、路径的 SHA256，Chunk ID 使用文档、路径和 Chunk Schema `2.1.0`。更改切分语义应升级 Schema。重跑验证稳定 ID 和相同的节点、引用内容。

双语按同一 CELEX、配对语言版本、类型和归一化路径对齐。`structural_match` 表示结构匹配，`needs_review` 用于位置匹配或子结构不同，`unmatched` 用于一侧缺失，`verified` 留给人工确认。`legal_references` 在最小拥有原文的 Node 片段上识别直接、组合、相对和外部引用。相对引用使用所在 Article、Paragraph、Annex 等结构查询。带明确欧盟文号时推导 CELEX，外部资料不在快照时保留 unresolved。存在多个候选时记录候选 ID。引用原始文本和版本随来源保存。

## 实测

| CELEX | 语言 | Article | Paragraph | Point | Subpoint | Definition | Annex | Recital | 节点 | 可检索 Chunk |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 02024R1689-20260727 | DE | 119 | 562 | 539 | 127 | 68 | 14 | 0 | 2,514 | 953 |
| 02024R1689-20260727 | EN | 119 | 562 | 539 | 127 | 68 | 14 | 0 | 2,514 | 955 |
| 32024R1689 | DE | 113 | 509 | 486 | 119 | 68 | 13 | 180 | 2,449 | 1,043 |
| 32024R1689 | EN | 113 | 509 | 486 | 119 | 68 | 13 | 180 | 2,449 | 1,047 |

Paragraph 含修法引文内部结构。共 3,998 个可检索 Chunk 和 265 个拆分父记录。整合版 Article 3 的定义 Chunk 最大 DE 906 字符、EN 820 字符。双语映射 4,945 条，其中结构匹配 4,517，人工待核验 428，unmatched 和 verified 均为 0。引用共 6,046 条，解析成功 3,812，未解析 2,193，有歧义 41。外部引用 1,793 条，其中 1,701 条未解析。

| Chunk 语料 | 最小 | 最大 | 平均 | 中位数 | P90 | P95 | 超过软阈值 | 超过硬阈值 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 整合 DE | 9 | 1,799 | 440.62 | 346 | 903 | 1,138 | 0 | 0 |
| 整合 EN | 5 | 1,749 | 400.80 | 309 | 820 | 1,071 | 0 | 0 |
| 原始 DE | 9 | 5,306 | 614.52 | 390 | 1,359 | 1,759 | 46 | 18 |
| 原始 EN | 5 | 4,905 | 549.73 | 349 | 1,185 | 1,619 | 39 | 11 |
| 全量 | 5 | 5,306 | 505.05 | 347 | 1,036 | 1,412 | 85 | 29 |

19 项测试通过，0 失败。包含结构、逐字符渲染、覆盖和无截断切分、引用偏移与目标、双语和读接口、稳定重建、外键和原子发布失败保护。Stage 01 验证同时通过。

## Bad Cases 与人工核验

- 29 个超过硬阈值的 Chunk 均为原始版 Recital。最长为德文第 158 项，5,306 字符。保留完整 Recital 并记录诊断。
- 原始版 EN 的 Article 1 标题末尾有源 XML 字符 U+0060，保留在文本和定位中。Annex II 的个别无编号列表项只有单词或短语，仍可通过 Annex 标题和上下文理解。
- 自动规则对跨片段引用、区间、连续省略、法案指代、带限定语的组合引用和跨法规修法引文覆盖有限。抽查 Article 6 至 Annex III 和德文指向 Directive 2011/93/EU 的组合引用，并加入常见误识别短语的回归检查。全量精确率和召回率待人工标注。
- 双语映射尚未进行语义核验。优先审核 `needs_review`，并在后续引用核验时查阅具体版本和原文。

## 运行与 Stage 03 接口

在项目根目录运行。

```powershell
G:\AI\envs\regulens\python.exe scripts/build_knowledge.py
G:\AI\envs\regulens\python.exe -m unittest discover -s tests -v
G:\AI\envs\regulens\python.exe scripts/validate_stage01.py
```

原始包已经随项目本地资料存放。需要重新导入时，保留 CELLAR 的 ZIP 与 HTTP 响应头，再运行导入工具。相同字节允许复用，已有文件内容不同会报错。

```powershell
foreach ($tag in @('deu','eng')) {
    curl.exe -fsSL -H 'Accept: application/zip;mtype=fmx4' -H "Accept-Language: $tag" -D "data/staging/original_$tag.headers" -o "data/staging/original_$tag.zip" https://publications.europa.eu/resource/celex/32024R1689
}
G:\AI\envs\regulens\python.exe scripts/import_original.py
```

```python
from regulens.knowledge import (
    db_path, query, get_article, get_paragraph, get_node, get_chunk,
    get_parent, get_children, get_references, get_bilingual_match,
)

db = db_path()
annex_iii = query(db, language="en", annex="III")
original = query(db, language="de", celex="32024R1689")
recitals = [chunk for chunk in original if chunk["unit_type"] == "recital"]
article_6 = get_article(db, 6, "en")[0]
paragraph = get_paragraph(db, 6, 2, "en")[0]
node = get_node(db, paragraph["node_id"])
children = get_children(db, node["node_id"])
outgoing = get_references(db, node["node_id"])
incoming = get_references(db, article_6["node_id"], incoming=True)
alignment = get_bilingual_match(db, node["node_id"])
```

`query` 默认固定整合版，接受 `celex`、`all_versions` 和语言版本标签，返回叶子 Chunk。`get_article`、`get_paragraph`、`get_children`、`get_references` 返回列表。`get_node`、`get_chunk`、`get_parent`、`get_bilingual_match` 返回字典或 `None`。`get_references` 只查询传入节点直接拥有的引用，遍历子树可汇总整条 Article。处理一批数据时复用 `db_path()` 返回的快照路径，确保整个批次读取同一版本。Python 模块位于 `src/`，直接运行自定义脚本时需将其加入 `PYTHONPATH`。
